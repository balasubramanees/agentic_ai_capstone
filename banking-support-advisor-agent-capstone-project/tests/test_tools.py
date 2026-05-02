import unittest
from tools.ticketing import create_incident_ticket
from agents.base_agent import get_logger

class TestBankingTools(unittest.TestCase):
    def test_incident_creation(self):
        result = create_incident_ticket.run("I lost my credit card")
        self.assertIn("INC-", result)
        self.assertIn("registered mobile number", result)

if __name__ == "__main__":
    unittest.main()
