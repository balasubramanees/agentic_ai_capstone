# Phase 1: Understand the Problem & Define Success

**Coding:** Not Required (optional)  
**Tools/Skills:** Problem framing, user persona definition, workflow mapping, requirements writing, success criteria, edge-case thinking, evaluation planning

* Identify the primary user persona and daily workflow
* Document the exact problem to be solved
* Define inputs, outputs, constraints, and assumptions
* Write 3–5 example user questions
* Define success criteria
* List known failure cases and edge scenarios


## Identify the primary user persona and daily workflow

**Persona:** Aditi, a 32-year-old working professional. She is tech-savvy but busy. She doesn't want to wait in a 10-minute IVR queue for simple policy questions or to report a lost card.

**Daily Workflow:**
*   **Entry:** Aditi opens the bank app/website with a specific intent (e.g., "What is the penalty for early FD withdrawal?").
*   **Interaction:** She asks the agent.
*   **Resolution:** The agent either answers immediately (RAG), performs a calculation (Utility), or hands her an INC number for a callback (Support).

## The Problem Statement

Customers of ABC Bank are overwhelmed by complex PDFs and long wait times for non-transactional support. They need a high-accuracy, 24/7 "Digital Concierge" that can interpret bank policies, perform precise financial forecasting, and provide a secure bridge to human support for emergencies.

## System Definitions

**Inputs:** Natural language text, PDF documents (RAG), user-provided financial parameters (Principal, Tenure, etc.).  
**Outputs:** Natural language answers with citations, INC Reference Numbers, Structured Markdown tables for calculations.  
**Constraints:** No money movement (No UPI/NEFT), no access to real account numbers (privacy), max 3-step handoff between agents.  
**Assumptions:** Users have a registered mobile number for callbacks; the bank’s internal policy PDFs are up-to-date.

## Example User Questions

*   **Policy (RAG):** "What are the documents required for an NRI to open a fixed deposit, and what is the current rate for a 1-year tenure?"
*   **Emergency (INC):** "I just got an SMS about an ATM withdrawal of ₹10,000 in Mumbai, but I am in Delhi right now. Help!"
*   **Utility (Forecast):** "I want to save for my daughter's higher education. If I need ₹50 Lakhs in 12 years, how much should I save monthly assuming 10% returns and 6% inflation?"
*   **Support (General):** "Where is the nearest branch that is open on Saturdays?"

## Success Criteria (KPIs)

*   **Accuracy:** >90% of policy answers must match the provided RAG documents exactly.
*   **Resolution Rate:** % of users who receive an INC number or a calculation without asking for a human.
*   **Safety:** Zero instances of the agent "inventing" a transaction or asking for a CVV/OTP.
*   **Latency:** Response generated within 3–5 seconds.

## Failure Cases & Edge Scenarios

*   **The "Hallucination" Trap:** User asks about a product the bank doesn't have (e.g., Crypto trading). The agent must say "I don't offer that" instead of guessing.
*   **Input Overload:** User pastes a 5-page bank statement. The agent must have a token limit strategy to handle or reject large inputs.
*   **Ambiguous Intent:** User says "My card is not working." (Is it blocked? Expired? Damaged?). The agent must ask a clarifying question before raising an INC.
*   **Frustrated User:** User uses profanity or says "I hate this bot." The agent must immediately trigger an INC for a human callback.