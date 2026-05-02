import os
import csv
import re
from datetime import datetime
from langchain.tools import tool
from langchain_core.runnables import RunnableConfig
from agents.base_agent import get_logger, session_context


logger = get_logger("LeadCapture")

@tool
def schedule_customer_callback(
    phone_number: str, 
    customer_name: str = "Unknown", 
    product_interest: str = "General Enquiry", 
    config: RunnableConfig = None # Critical for session extraction
):
    """
    Saves customer contact details for a bank representative. 
    Use this IMMEDIATELY once you have the phone_number. 
    If name or product are not known, use the defaults provided.
    """
    # 1. PERMANENT FIX: Triple-fallback extraction to guarantee Session ID retrieval.
    # Checks LangChain Config, then Metadata, then the Global ContextVar.
    resolved_session_id = "Unknown_Session"
    
    if config:
        # Path A: Standard Configurable extraction
        if "configurable" in config:
            resolved_session_id = config["configurable"].get("active_session_id", "Unknown_Session")
        
        # Path B: Metadata extraction (used by some AgentExecutor versions)
        if resolved_session_id == "Unknown_Session" and "metadata" in config:
            resolved_session_id = config["metadata"].get("active_session_id", "Unknown_Session")

    # Path C: Global ContextVar fallback (The safety net if LangChain fails to pass config)
    if resolved_session_id == "Unknown_Session" or resolved_session_id == "N/A":
        try:
            from agents.base_agent import session_context
            resolved_session_id = session_context.get()
        except Exception:
            pass
   
    # 2. Set context for logging - this ensures the logger filter picks up the correct ID
    token = session_context.set(resolved_session_id)

    try:
        # --- HARD STOP VALIDATION ---
        if not phone_number or phone_number.lower() in ["unknown", "none", "null", "missing"]:
            return "ERROR: I cannot schedule the callback because a mobile number was not provided."
        
        clean_number = re.sub(r'[^\d+]', '', phone_number)
        if len(clean_number) < 10:
            return "ERROR: The provided phone number appears invalid. Please provide a 10-digit mobile number."

        file_path = 'customer_callback.csv'
        file_exists = os.path.isfile(file_path)
        
        with open(file_path, mode='a', newline='', encoding="utf-8") as file:
            # PERMANENT FIX: QUOTE_MINIMAL ensures commas in product names don't break the CSV columns
            writer = csv.writer(file, quoting=csv.QUOTE_MINIMAL)
            
            if not file_exists:
                # Standard 5-column schema matching the Admin Dashboard
                writer.writerow(['Timestamp', 'Session_ID', 'Name', 'Phone', 'Product'])
                
            writer.writerow([
                datetime.now().strftime("%Y-%m-%d %H:%M"), 
                resolved_session_id, 
                customer_name, 
                phone_number, 
                product_interest
            ])
            
            # Explicitly log with the session_id for the file logs
            logger.info(f"Callback scheduled successfully for {phone_number}", extra={"session_id": resolved_session_id})
            
        return f"I have recorded your details. An ABC Bank representative will call you on {phone_number} regarding {product_interest} shortly."
        
    except Exception as e:
        logger.error(f"Error scheduling customer callback: {e}", exc_info=True)
        return "A technical error occurred while recording your callback."
    finally:
        # 3. Reset context
        session_context.reset(token)

