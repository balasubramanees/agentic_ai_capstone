from langchain.tools import tool
import csv
import os
from datetime import datetime

@tool
def schedule_customer_callback(phone_number: str, customer_name: str = "Unknown", product_interest: str = "General Enquiry"):
    """
    Saves customer contact details for a bank representative. 
    Use this IMMEDIATELY once you have the phone_number. 
    If name or product are not known, use the defaults provided.
    """
    file_path = 'customer_callbacks.csv'
    file_exists = os.path.isfile(file_path)
    
    with open(file_path, mode='a', newline='') as file:
        writer = csv.writer(file)
        if not file_exists:
            writer.writerow(['Timestamp', 'Name', 'Phone', 'Product'])
        writer.writerow([datetime.now().strftime("%Y-%m-%d %H:%M"), customer_name, phone_number, product_interest])
    
    return f"I have recorded your details. An ABC Bank representative will call you on {phone_number} shortly regarding your {product_interest} enquiry."
