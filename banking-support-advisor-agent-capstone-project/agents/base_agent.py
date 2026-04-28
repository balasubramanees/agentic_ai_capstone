import os
import re
import logging
from abc import ABC, abstractmethod
from langchain_openai import ChatOpenAI

class BaseBankingAgent(ABC):
    def __init__(self, agent_name: str):
        self.agent_name = agent_name
        self._setup_logging()
        
        # Initialize LLM
        self.llm = ChatOpenAI(
            model="gpt-4o", 
            temperature=0,
            max_tokens=150,
            top_p=1
        )

    def _setup_logging(self):
        """Forces the logger to append to the file with proper formatting."""
        self.logger = logging.getLogger(self.agent_name)
        self.logger.setLevel(logging.INFO)

        if self.logger.hasHandlers():
            self.logger.handlers.clear()

        log_path = os.path.abspath('banking_system.log')
        file_handler = logging.FileHandler(log_path, mode='a')
        
        formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s', 
                                      datefmt='%Y-%m-%d %H:%M:%S')
        file_handler.setFormatter(formatter)
        self.logger.addHandler(file_handler)
        file_handler.flush()
        
        self.logger.info(f"--- Logger initialized for {self.agent_name} ---")

    def scrub_pii(self, text: str) -> str:
        """Redacts sensitive banking information using regex."""
        patterns = {
            # Matches 10 or more consecutive digits (Account Numbers)
            r"\b\d{10,}\b": "[ACCOUNT_REDACTED]",
            # Matches standard 16-digit card format
            r"\b\d{4}-\d{4}-\d{4}-\d{4}\b": "[CARD_REDACTED]",
            # Matches standard email format
            r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b": "[EMAIL_REDACTED]"
        }
        
        for pattern, replacement in patterns.items():
            text = re.sub(pattern, replacement, text)
        return text

    def load_prompt(self, filename: str) -> str:
        """Loads prompt text from the prompts directory."""
        path = os.path.join(os.path.dirname(__file__), '..', 'prompts', filename)
        try:
            with open(path, "r") as f:
                return f.read()
        except FileNotFoundError:
            self.logger.error(f"Prompt file {filename} not found at {path}")
            raise

    def run(self, user_input: str, session_id: str = "default_user"):
        """The standard entry point that handles logging and PII for all agents."""
        self.logger.info(f"Interaction Start [Session: {session_id}]")
        self.logger.info(f"User Input: {user_input}")

        if len(user_input) > 500:
            self.logger.warning(f"Blocked input due to length: {len(user_input)}")
            return "Error: Input too long."

        try:
            # Call the specific implementation in the child class
            # This returns a dictionary, e.g., {"output": "Hello...", ...}
            raw_response_dict = self._execute_agent_logic(user_input, session_id)
            
            # Extract the string from the 'output' key
            # Fallback to empty string if 'output' is missing
            raw_text = raw_response_dict.get("output", "")
            
            # Scrub ONLY the string for privacy
            final_output = self.scrub_pii(raw_text)
            
            self.logger.info(f"Agent Output: {final_output}")
            self.logger.info(f"Interaction End [Session: {session_id}]")
            return final_output

        except Exception as e:
            self.logger.error(f"Execution Error: {str(e)}", exc_info=True)
            return "I am sorry, I encountered a technical error. Please try again later."


    @abstractmethod
    def _execute_agent_logic(self, user_input: str, session_id: str):
        """Child classes must implement the actual tool-calling / LLM logic here."""
        pass
