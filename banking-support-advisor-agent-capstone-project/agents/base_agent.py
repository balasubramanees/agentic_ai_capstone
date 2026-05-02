import os
import re
import logging
import csv
from abc import ABC, abstractmethod
from contextvars import ContextVar
from langchain_openai import ChatOpenAI

session_context = ContextVar("session_id", default="N/A")

# --- GLOBAL PII AND SESSION FILTER ---
class PIIAndSessionFilter(logging.Filter):
    def filter(self, record):
        # Bind session_id dynamically to the log record if it doesn't exist
        if not hasattr(record, 'session_id'):
            record.session_id = session_context.get()
            
        if isinstance(record.msg, str):
            # Redact both alphanumeric and numeric account numbers after relevant keywords
            patterns = [
                r"(?i)(?:account|acc|acct|no|#|a/c|s\.b\.|savings|loan|current|ref)[^\w\d]{0,3}[A-Z]{2,5}\d{4,15}",
                r"(?i)(?:account|acc|acct|no|#|a/c|s\.b\.|savings|loan|current|ref)(?:\s+\w+){0,3}\s*[:#\-\.]?\s*\d{8,18}"
            ]
            for pattern in patterns:
                record.msg = re.sub(pattern, "[ACCOUNT_REDACTED]", record.msg)
            
        return True

# --- Shared Logger Utility (Global Method) ---
def get_logger(name: str = None, level: int = None):
    """
    Returns a logger with consistent formatting and level.
    """
    logger = logging.getLogger(name or 'banking_system')
    
    if level is None:
        level_str = os.getenv('LOG_LEVEL', 'INFO').upper()
        level = getattr(logging, level_str, logging.INFO)
    logger.setLevel(level)
    
    if not logger.handlers:
        log_path = os.path.abspath('banking_system.log')
        file_handler = logging.FileHandler(log_path, mode='a')
        
        # INJECTED: [%(session_id)s] directly into the formatter
        file_handler.setFormatter(logging.Formatter(
            '%(asctime)s - [%(session_id)s] - %(name)s - %(levelname)s - %(message)s'
        ))
        logger.addHandler(file_handler)
        
    # Bind the combined PII + Session Filter
    if not any(isinstance(f, PIIAndSessionFilter) for f in logger.filters):
        logger.addFilter(PIIAndSessionFilter())
        
    return logger

class BaseBankingAgent(ABC):
    def __init__(self, agent_name: str):
        self.agent_name = agent_name
        self.logger = get_logger(self.agent_name)
        self.llm = ChatOpenAI(model="gpt-4o", temperature=0)

    def scrub_pii(self, text: str) -> str:
        """
        Scrub all PII except phone numbers. 
        Account numbers, card numbers, and emails are redacted.
        """
        # 1. Fallback: Catch standalone alphanumeric accounts (like CICIK4849489)
        text = re.sub(r"\b[A-Z]{2,5}\d{4,15}\b", "[ACCOUNT_REDACTED]", text)

        patterns = {
            # Alphanumeric accounts tied to keywords
            r"(?i)(?:account|acc|acct|no|#|a/c|s\.b\.|savings|loan|current|ref)[^\w\d]{0,3}[A-Z]{2,5}\d{4,15}": "[ACCOUNT_REDACTED]",
            # Numeric accounts tied to keywords (8 to 18 digits)
            r"(?i)(?:account|acc|acct|no|#|a/c|s\.b\.|savings|loan|current|ref)(?:\s+\w+){0,3}\s*[:#\-\.]?\s*\d{8,18}": "[ACCOUNT_REDACTED]",
            # Standard Card format
            r"\b\d{4}-\d{4}-\d{4}-\d{4}\b": "[CARD_REDACTED]",
            # Standard Email format
            r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b": "[EMAIL_REDACTED]"
        }
        
        # Apply the dict rules
        for pattern, replacement in patterns.items():
            text = re.sub(pattern, replacement, text)

        return text

    def load_prompt(self, filename: str) -> str:
        path = os.path.join(os.path.dirname(__file__), '..', 'prompts', filename)
        with open(path, "r") as f:
            return f.read()

    def run(self, user_input: str, session_id: str = "default_user"):
        token = session_context.set(session_id)
        logger = getattr(self, 'logger', logging.getLogger(self.agent_name))
        
        # Helper to automatically pass extra={"session_id": ...} to logging statements
        def log_with_session(msg, level="info"):
            getattr(logger, level)(msg, extra={"session_id": session_id})

        try:
            # --- STEP 1: EXTRACT PHONE NUMBER ---
            phone_pattern = r"(?:\+91|91|0)?\s*[6-9]\d{9}\b"
            phone_match = re.search(phone_pattern, user_input)
            
            # --- STEP 2: CONTEXT CORRELATION ---
            # Fetch the conversation history to check the previous turn
            session_history = getattr(self, 'session_history', {})
            chat_history = session_history.get(session_id, None)
            
            context_is_callback = False
            
            if chat_history and len(chat_history.messages) >= 1:
                # 1. Check what the Assistant just said or asked for
                last_bot_message = chat_history.messages[-1].content.lower()
                
                # 2. Check the previous User message if available (2 turns back)
                last_user_message = ""
                if len(chat_history.messages) >= 2:
                    last_user_message = chat_history.messages[-2].content.lower()
                
                # Keywords indicating we are in a callback/phone collection flow
                phone_keywords = ["phone", "mobile", "callback", "call back", "contact", "reach you"]
                
                # Correlate: If EITHER the bot asked for it, OR the user requested it in the previous turn
                if any(kw in last_bot_message for kw in phone_keywords) or \
                   any(kw in last_user_message for kw in phone_keywords):
                    context_is_callback = True

            # Now we decide based on that correlation
            is_valid_phone_flow = False
            extracted_phone = None
            
            banking_context = r"(?i)\baccount\b|\bacc\b|\bacct\b|\ba/c\b|savings|loan|current"
            has_banking_context = re.search(banking_context, user_input)

            # Scenario A: Phone provided during an active callback conversation flow
            if phone_match and context_is_callback and not has_banking_context:
                extracted_phone = phone_match.group().strip()
                is_valid_phone_flow = True
                safe_input = user_input 
                log_with_session(f"User Input: {user_input} (Correlated as Phone Number)")
                
            # Scenario B: User inputs just a raw 10-digit number out of the blue
            elif user_input.strip().isdigit() and len(user_input.strip()) == 10 and context_is_callback:
                extracted_phone = user_input.strip()
                is_valid_phone_flow = True
                safe_input = user_input 
                log_with_session(f"User Input: {safe_input} (Raw Phone Number input)")

            # --- STEP 3: CONSOLIDATED CSV WRITING (FIXED SCHEMA) ---
            if is_valid_phone_flow and extracted_phone:
                csv_path = "customer_callback.csv"
                file_exists = os.path.isfile(csv_path)
                from datetime import datetime
                timestamp = datetime.now().strftime("%Y-%m-%d %H:%M")
                
            #     with open(csv_path, "a", newline="", encoding="utf-8") as f:
            #         # FIX: Match the 5-column schema and use QUOTE_MINIMAL to avoid ParserErrors
            #         writer = csv.writer(f, quoting=csv.QUOTE_MINIMAL)
            #         if not file_exists:
            #             writer.writerow(['Timestamp', 'Session_ID', 'Name', 'Phone', 'Product'])
                    
            #         # Consistent 5-column record
            #         writer.writerow([timestamp, session_id, "Unknown", extracted_phone, "General Enquiry"])
                
                log_with_session(f"Implicit Callback Lead Saved: {extracted_phone}")

            # --- STEP 4: APPLY SCRUBBING ---
            if not is_valid_phone_flow:
                # Apply your standard PII rules
                safe_input = self.scrub_pii(user_input)
                
                # Fallback scrub for plain 10-18 digit account numbers
                safe_input = re.sub(r"\b\d{10,18}\b", "[ACCOUNT_REDACTED]", safe_input)
                log_with_session(f"User Input: {safe_input}")
            else:
                safe_input = user_input

            # --- STEP 5: LOGIC GATE BLOCKING ---
            # Boundaries ensure short keywords don't break on words like "number"
            acc_pattern = r"(?i)(?:\baccount\b|\bacc\b|\bacct\b|\bno\b|#|\ba/c\b|s\.b\.|savings|loan|current|ref)(?:\s+\w+){0,3}\s*[:#\-\.]?\s*\d{8,18}"
            
            if not is_valid_phone_flow:
                if re.search(acc_pattern, user_input) or "[ACCOUNT_REDACTED]" in safe_input:
                    log_with_session("Blocked execution due to account number presence.")
                    return "⚠️ I cannot assist with specific transactions or account-level details. Please avoid entering account numbers for security reasons."

            # --- STEP 6: PROCEED IF SAFE ---
            response_dict = self._execute_agent_logic(safe_input, session_id)
            # Ensure the output string is returned
            output_text = response_dict.get("output", "") if isinstance(response_dict, dict) else str(response_dict)
            return self.scrub_pii(output_text)

        except Exception as e:
            log_with_session(f"Error: {e}", level="error")
            return "A technical error occurred."
        finally:
            # CLEAN UP CONTEXT
            session_context.reset(token)


    @abstractmethod
    def _execute_agent_logic(self, user_input: str, session_id: str):
        pass
