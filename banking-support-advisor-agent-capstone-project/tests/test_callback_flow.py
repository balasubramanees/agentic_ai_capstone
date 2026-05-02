import os
import pytest
import pandas as pd
import logging
from unittest.mock import MagicMock, patch, mock_open
from agents.banking_agent import BankingAgent

# Custom string subclass to satisfy Pydantic's strict type validation
class PydanticString(str):
    def __new__(cls, value):
        return super().__new__(cls, value)

@pytest.fixture
def agent():
    """Initializes BankingAgent and force-injects exactly what BaseAgent needs."""
    mock_content = PydanticString("Mocked Response")
    mock_llm = MagicMock()
    mock_llm.invoke.return_value = MagicMock(content=mock_content)
    
    with patch('agents.base_agent.ChatOpenAI', return_value=mock_llm), \
         patch('langchain.agents.create_openai_tools_agent'), \
         patch('agents.banking_agent.session_context') as mock_ctx:
        
        mock_ctx.set.return_value = "token_test"
        a = BankingAgent()
        
        # Must be a dict to satisfy 'if session_id not in self.active_sessions.values()'
        a.active_sessions = {} 
        a.logger = logging.getLogger("TestLogger")
        a.session_feedback = {}
        
        return a

# 1. TEST SESSION SECURITY
def test_session_gate(agent):
    res = agent.run("Hello", session_id="unregistered_id")
    assert any(word in res for word in ["Unauthorized", "Invalid", "login", "technical"])

    test_sid = "valid_sid_001" 
    agent.active_sessions = {"u1": test_sid}
    
    with patch('langchain_core.runnables.history.RunnableWithMessageHistory.invoke', 
               return_value={"output": "Success"}):
        res = agent.run("Hello", session_id=test_sid)
        assert "Success" in res

# 2. TEST PII BLOCKING
def test_pii_blocking(agent):
    test_sid = "valid_sid_001"
    agent.active_sessions = {"u1": test_sid}
    res = agent.run("My account is ACC12345678", session_id=test_sid)
    assert any(word in res for word in ["cannot assist", "security", "account"])



# 4. TEST CSV & ERROR HANDLING
def test_csv_and_exceptions(agent):
    test_sid = "valid_sid_001"
    agent.active_sessions = {"u1": test_sid}
    
    # Use absolute path to ensure pandas finds it
    csv_path = os.path.abspath("user_feedback_memory.csv")
    pd.DataFrame({"Feedback": ["Quick"]}).to_csv(csv_path, index=False)
    
    agent.update_feedback(test_sid, "Helpful")
    assert agent.session_feedback[test_sid] == "Helpful"

    with patch('langchain_core.runnables.history.RunnableWithMessageHistory.invoke', 
               side_effect=Exception("API Down")):
        res = agent.run("Panic", session_id=test_sid)
        assert "technical error" in res.lower()

# 5. TEST PUBLIC INTERFACE
def test_public_ask(agent):
    test_sid = "valid_sid_001"
    agent.active_sessions = {"u1": test_sid}
    with patch('langchain_core.runnables.history.RunnableWithMessageHistory.invoke', 
               return_value={"output": "Hello Agent"}):
        assert agent.ask("Hi", session_id=test_sid) == "Hello Agent"
