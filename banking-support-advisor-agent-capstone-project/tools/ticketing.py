
import random
from langchain.tools import tool
from agents.base_agent import get_logger

# Use shared logger
logger = get_logger(__name__)

@tool
def create_incident_ticket(issue_description: str):
    """Call this when a user reports an emergency, lost card, or needs a human call back."""
    try:
        inc_number = f"INC-{random.randint(10000, 99999)}"
        logger.info(f"Created incident ticket {inc_number} for issue: {issue_description}")
        return f"Emergency logged. Incident Number: {inc_number}. A banking support person will call your registered mobile number shortly."
    except Exception as e:
        logger.error("Error creating incident ticket", exc_info=True)
        return "A technical error occurred while logging the incident."
