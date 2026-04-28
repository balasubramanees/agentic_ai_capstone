import os
from dotenv import load_dotenv
from agents.banking_agent import BankingAgent

load_dotenv()

def test_callback_flow_execution():
    # 1. Initialize the agent 
    # (Ensure BankingAgent's _init_agent_executor has executor verbose=True)
    agent = BankingAgent()
    
    session_id = "pytest_session_001"
    
    print("\n--- Turn 1: Sending Intent ---")
    res1 = agent.run("I want to open a mutual fund account", session_id=session_id)
    print(f"Agent Response: {res1}")
    
    print("\n--- Turn 2: Sending Phone Number ---")
    # This is where the tool should trigger
    response = agent.run("9876543210", session_id=session_id)
    print(f"Agent Response: {response}")
    
    # 3. Assertions
    assert os.path.exists('customer_callbacks.csv'), "CSV file was not created!"
    with open('customer_callbacks.csv', 'r') as f:
        content = f.read()
        assert "9876543210" in content, "Phone number not found in CSV!"
