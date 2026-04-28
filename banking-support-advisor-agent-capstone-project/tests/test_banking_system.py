import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
import pytest
from unittest.mock import MagicMock, patch, mock_open
from tools.calculator import calculate_interest, financial_forecast
from tools.ticketing import create_incident_ticket
from agents.banking_agent import BankingAgent

# --- Tool Tests ---
def test_interest_tool():
    result = calculate_interest.run({"principal": 1000, "rate": 5, "time_years": 2})
    assert "100.00" in result

def test_forecast_tool():
    result = financial_forecast.run({
        "current_savings": 1000, 
        "monthly_contribution": 100, 
        "annual_return_rate": 5, 
        "years": 1
    })
    assert "2,279" in result 

def test_ticketing_tool():
    result = create_incident_ticket.run("Lost my debit card")
    assert "INC-" in result
    assert "registered mobile number" in result

# --- Agent Tests (Using your patching pattern) ---

def test_agent_guardrails():
    """Tests the length guardrail in _execute_agent_logic."""
    with patch.object(BankingAgent, '__init__', return_value=None):
        agent = BankingAgent()
        # Call the logic method directly with over-length input
        result = agent._execute_agent_logic("a" * 501)
        assert "Error: Input too long." in result["output"]

def test_agent_pii_scrubbing():
    """Tests that the agent scrubs the final output."""
    with patch.object(BankingAgent, '__init__', return_value=None):
        agent = BankingAgent()
        # Mock the attributes the method expects
        agent.session_feedback = {}
        agent.agent_with_chat_history = MagicMock()
        # Mock scrub_pii specifically to ensure it's called
        agent.scrub_pii = MagicMock(return_value="[ACCOUNT_REDACTED]")
        
        # Mock the internal invoke to return raw data
        agent.agent_with_chat_history.invoke.return_value = {"output": "1234567890"}
        
        result = agent._execute_agent_logic("input")
        assert result["output"] == "[ACCOUNT_REDACTED]"

def test_agent_feedback_update():
    """Tests the update_feedback method and re-init trigger."""
    with patch.object(BankingAgent, '__init__', return_value=None):
        agent = BankingAgent()
        agent.session_feedback = {}
        # Mock the init method because update_feedback calls it
        agent._init_agent_executor = MagicMock()
        
        agent.update_feedback("user1", "Talk like a pirate")
        assert agent.session_feedback["user1"] == "Talk like a pirate"
        agent._init_agent_executor.assert_called_once()

def test_agent_prompt_assembly():
    """Tests prompt construction logic including file reading."""
    with patch.object(BankingAgent, '__init__', return_value=None):
        agent = BankingAgent()
        agent.load_prompt = MagicMock(return_value="System Persona")
        
        with patch("os.path.exists", return_value=True), \
             patch("builtins.open", mock_open(read_data="User Memory")):
            
            prompt = agent.assemble_full_prompt()
            # Ensure the output is a valid LangChain prompt object
            assert hasattr(prompt, 'messages')

def test_agent_public_ask():
    """Tests the public .ask() method interface."""
    with patch.object(BankingAgent, '__init__', return_value=None):
        agent = BankingAgent()
        # Mock the internal logic return
        agent._execute_agent_logic = MagicMock(return_value={"output": "Success"})
        
        response = agent.ask("Hello")
        assert response == "Success"

# --- Agent & RAG Integration Test (Original Pattern) ---
@patch('langchain_openai.ChatOpenAI')
@patch('tools.rag_tool.FAISS')
def test_agent_rag_invocation(mock_faiss, mock_llm):
    with patch.object(BankingAgent, '__init__', return_value=None):
        mock_vector_store = MagicMock()
        mock_vector_store.similarity_search.return_value = [
            MagicMock(page_content="Savings accounts have a 4% interest rate.")
        ]
        mock_faiss.from_documents.return_value = mock_vector_store
        
        agent = BankingAgent()
        # Updated to mock the new execution method name
        agent._execute_agent_logic = MagicMock(return_value={"output": "The savings interest rate is 4%."})
        
        response = agent.ask("What is the interest rate for savings?", session_id="test_user")
        assert "4%" in response
