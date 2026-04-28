import random
from langchain.tools import tool

@tool
def create_incident_ticket(issue_description: str):
    """Call this when a user reports an emergency, lost card, or needs a human call back."""
    inc_number = f"INC-{random.randint(10000, 99999)}"
    return f"Emergency logged. Incident Number: {inc_number}. A banking support person will call your registered mobile number shortly."
