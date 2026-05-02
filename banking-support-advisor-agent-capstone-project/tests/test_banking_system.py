import os
import re
import logging
from abc import ABC, abstractmethod
from langchain_openai import ChatOpenAI

# --- GLOBAL PII FILTER ---
class PIIFilter(logging.Filter):
    def filter(self, record):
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
    Returns a logger with consistent formatting and level, as used by BaseBankingAgent.
    Level can be set via argument, environment variable LOG_LEVEL, or defaults to INFO.
    """
    logger = logging.getLogger(name or 'banking_system')
    
    # Determine log level
    if level is None:
        level_str = os.getenv('LOG_LEVEL', 'INFO').upper()
        level = getattr(logging, level_str, logging.INFO)
    logger.setLevel(level)
    
    # Only add handler if not already present
    if not logger.handlers:
        log_path = os.path.abspath('banking_system.log')
        file_handler = logging.FileHandler(log_path, mode='a')
        file_handler.setFormatter(logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s'))
        logger.addHandler(file_handler)
        
    # Always ensure PII protection is attached to the global logger trace
    if not any(isinstance(f, PIIFilter) for f in logger.filters):
        logger.addFilter(PIIFilter())
        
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
        # Pattern used to trigger physical block (looks for account keywords + digits)
        acc_pattern = r"(?i)(?:account|acc|acct|no|#|a/c|s\.b\.|savings|loan|current|ref)(?:\s+\w+){0,3}\s*[:#\-\.]?\s*\d{8,18}"
        
        logger = getattr(self, 'logger', logging.getLogger(self.agent_name))

        # --- STEP 1: DETECT PHONE NUMBERS FIRST ---
        # Look for standard 10-digit mobile numbers or numbers with country codes
        # We save it immediately to the leads file before any scrubbing destroys it
        phone_pattern = r"(?:\+91|91|0)?\s*[6-9]\d{9}\b"
        phone_match = re.search(phone_pattern, user_input)
        
        # Check if the user is explicitly talking about accounts nearby
        banking_context = r"(?i)account|acc|acct|a/c|savings|loan|current"
        has_banking_context = re.search(banking_context, user_input)

        if phone_match and not has_banking_context:
            with open("captured_leads_phones.txt", "a") as f:
                f.write(f"{phone_match.group().strip()}\n")

        # --- STEP 2: SCRUB SENSITIVE LOGS ---
        safe_input = self.scrub_pii(user_input)
        
        # Special case: If it's a pure 10-digit number and we didn't save it as a phone,
        # it is likely an account number without a keyword. Scrub it for the logs.
        if not phone_match and re.search(r"\b\d{10,18}\b", safe_input):
            safe_input = re.sub(r"\b\d{10,18}\b", "[ACCOUNT_REDACTED]", safe_input)

        logger.info(f"User Input: {safe_input}")

        # --- STEP 3: LOGIC GATE BLOCKING ---
        # We ONLY block if the input had account keywords or standalone alphanumeric accounts
        is_blocked = (
            re.search(acc_pattern, user_input) or 
            re.search(r"\b[A-Z]{2,5}\d{4,15}\b", user_input)
        )

        if is_blocked:
            logger.info("Blocked execution due to account number presence.")
            return "⚠️ I cannot assist with specific transactions or account-level details. Please avoid entering account numbers for security reasons."

        # --- STEP 4: PROCEED IF SAFE ---
        try:
            response_dict = self._execute_agent_logic(safe_input, session_id)
            return self.scrub_pii(response_dict.get("output", ""))
        except Exception as e:
            logger.error(f"Error: {e}", exc_info=True)
            return "A technical error occurred."

    @abstractmethod
    def _execute_agent_logic(self, user_input: str, session_id: str):
        pass
