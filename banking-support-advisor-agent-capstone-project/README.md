# 🏦 ABC Bank Support Advisor AI Agent

An intelligent, multi-layered banking assistant designed to handle product inquiries, interest calculations, and lead generation while maintaining strict data privacy (PII) and session-based security.

---

## 1. Problem Statement
Traditional banking support often struggles with long wait times and fragmented information. Customers need instant, accurate details about products (loans, accounts, rates) without compromising their sensitive data. This project provides a secure, AI-driven interface that acts as a "Smart Advisor" using internal bank documents as a source of truth via Retrieval-Augmented Generation (RAG).

---

## 2. Package Structure
```text
├── agents/
│   ├── base_agent.py          # Abstract base: handles PII gates & session security
│   └── banking_agent.py       # Main logic: tool orchestration & memory management
├── docs/                      # Knowledge Repository: ABC Bank product PDFs
├── prompts/                   # Static system persona instructions (system_persona.txt)
├── tools/
│   ├── ticketing.py           # Incident ticket generation
│   ├── calculator.py          # Financial math tools (Interest Calculation)
│   ├── rag_tool.py            # FAISS vector search implementation
│   └── lead_capture.py        # Lead generation & callback logging
├── tests/                     # Pytest suite for security & logic coverage
├── app.py                     # Streamlit frontend & Admin Dashboard
├── banking_system.log         # Redacted system traces
├── user_feedback_memory.csv   # Historical user style preferences
├── customer_callback.csv      # Captured leads for the bank
└── .env                       # Environment credentials (API Keys/Admin login)
```

---

## 3. Installation (`requirements.txt`)
Ensure you have Python 3.9+ installed. Install the necessary libraries using pip:
```bash
pip install -r requirements.txt
```
*Key dependencies: `langchain`, `langchain-openai`, `streamlit`, `faiss-cpu`, `pandas`, `pypdf`.*

---

## 4. Running the Project
To launch the Streamlit chat interface and Admin Dashboard:
```bash
streamlit run app.py
```

---

## 5. Configuration (`.env`)
Create a `.env` file in the root directory. It **must** contain:
* `OPENAI_API_KEY`: Your OpenAI API key.
* `ADMIN_USERNAME`: Username for the Admin Dashboard login.
* `ADMIN_PASSWORD`: Password for the Admin Dashboard login.
* `LOG_LEVEL`: Set to `INFO` or `DEBUG`.

---

## 6. Knowledge Repository (`/docs`)
The `/docs` folder acts as the **ABC Bank Knowledge Base**. You can add customized PDF documents (e.g., *Home_Loan_Features.pdf*, *Savings_Account_Guide.pdf*) here. The agent uses these files as its exclusive factual source, ensuring it provides bank-approved information only.

---

## 7. Agents & Functions
* **BaseBankingAgent**: The security gatekeeper. It enforces session validation, manages the `active_sessions` registry, and runs global PII scrubbing on every input/output.
* **BankingAgent**: The primary orchestrator. It initializes the `AgentExecutor`, manages chat history, retrieves user feedback from the CSV, and decides which tool to trigger based on user intent.

---

## 8. Tools & Functions
* **`search_banking_docs`**: The RAG engine. It performs similarity searches across bank PDFs using FAISS.
* **`calculate_interest`**: A specialized tool for precise financial interest math.
* **`create_incident_ticket`**: Logs formal complaints for technical or transaction issues.
* **`schedule_customer_callback`**: Captures customer intent and logs leads for follow-up.

---

## 9. Logging & Session ID
* **Session ID**: Every user is assigned a unique UUID (e.g., `session_24886ca2`). This ensures that chat history and feedback remain private and siloed to that specific user.
* **Logging**: All system events are saved to `banking_system.log`. A custom **PIIFilter** ensures that any sensitive data (like account numbers) is redacted in the logs as `[ACCOUNT_REDACTED]`.

---

## 10. Customer Feedback Loop
Users can submit style preferences in the sidebar (e.g., "Be more formal").
* **Storage**: Feedback is saved to `user_feedback_memory.csv`.
* **Dynamic Injection**: The agent retrieves the last 5 feedback entries for the specific `SessionID` and injects them into the system prompt at the start of every turn to adapt its persona.

---

## 11. User Callback Functionality
When the agent detects a phone number and a request for a callback, it triggers the lead capture tool. Leads are securely logged into `customer_callback.csv` with the timestamp, session ID, and the relevant product interest.

---

## 12. PII Data Handling
The system implements multi-stage PII protection:
* **Blocking**: Specific patterns (Account Numbers like SB123456789) are physically blocked from reaching the LLM.
* **Redaction**: Card numbers and emails are automatically masked in the chat UI and logs using regex-based scrubbing.

---

## 13. Running Pytest
To verify 100% code coverage and ensure security gates are functioning:
```bash
pytest --cov=agents.banking_agent --cov=agents.base_agent tests/test_callback_flow.py
```

---

## 14. Admin Dashboard
Staff can log in via the sidebar to access the Admin Control Center:
1. **View Leads**: Monitor customer callback requests in real-time.
2. **Monitor Feedback**: Review user feedback to improve service quality.
3. **Knowledge Management**: View and sync the documentation repository.

---

## 15. RAG Document Syncup
To update the agent with new PDF information:
1. Upload the new PDF to the `/docs` folder.
2. Log in as **Admin** in the sidebar.
3. Click **"Sync Knowledge Base"**.
The system will rebuild the FAISS vector index, making the new information immediately available to the agent for future queries.
