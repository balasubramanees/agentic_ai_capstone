import pytest

from agents.banking_agent import BankingAgent
from agents.base_agent import get_logger

@pytest.fixture
def agent():
    return BankingAgent()

def test_scrubber_logic(agent):
    """Test the scrubber directly without needing logs or LLM calls."""
    test_cases = [
        ("Account 1234567890", "[ACCOUNT_REDACTED]", "1234567890"),
        ("My card is 1111-2222-3333-4444", "[CARD_REDACTED]", "1111-2222"),
        ("Email me at user@bank.com", "[EMAIL_REDACTED]", "user@bank.com")
    ]

    for raw, expected_tag, raw_val in test_cases:
        scrubbed = agent.scrub_pii(raw)
        
        # 1. Verify the replacement tag is there
        assert expected_tag in scrubbed, f"Expected {expected_tag} in '{scrubbed}'"
        
        # 2. Verify the sensitive value is GONE
        assert raw_val not in scrubbed, f"Found sensitive value {raw_val} in '{scrubbed}'"


def test_scrubber_preserves_normal_text(agent):
    """Ensure it doesn't redact numbers that aren't PII (like years)."""
    normal_text = "The year is 2024 and I have 50 dollars."
    assert agent.scrub_pii(normal_text) == normal_text
