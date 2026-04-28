import os
from agents.base_agent import BaseBankingAgent
from tools.ticketing import create_incident_ticket
from tools.calculator import calculate_interest
from tools.rag_tool import search_banking_docs 
from tools.lead_capture import schedule_customer_callback

from langchain.agents import AgentExecutor, create_openai_tools_agent
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_core.runnables.history import RunnableWithMessageHistory
from langchain_community.chat_message_histories import ChatMessageHistory
from langchain_core.runnables import ConfigurableFieldSpec

class BankingAgent(BaseBankingAgent):
    def __init__(self):
        # Initialize base class (assumes BaseBankingAgent handles LLM setup)
        super().__init__(agent_name="BankingAgent")
        self.tools = [
            create_incident_ticket, 
            calculate_interest, 
            search_banking_docs, 
            schedule_customer_callback
        ]
        self.session_history = {}
        self.session_feedback = {} 
        self._init_agent_executor()

    def assemble_full_prompt(self):
        """Builds the dynamic system prompt with memory and safety rules."""
        system_persona = self.load_prompt("system_persona.txt")
        
        user_memory = ""
        if os.path.exists("user_feedback_memory.txt"):
            with open("user_feedback_memory.txt", "r") as f:
                user_memory = f.read()

        full_system_message = (
            f"{system_persona}\n\n"
            "CRITICAL: Be extremely concise.\n"
            f"USER STYLE PREFERENCES:\n{user_memory}\n"
            "CURRENT SESSION ADJUSTMENTS:\n{session_feedback}\n\n"
            "⚠️ MANDATORY SAFETY RULES:\n"
            "- If the user provides a phone number, IMMEDIATELY call 'schedule_customer_callback'.\n"
            "- Do not validate the number yourself; let the tool handle it."
        )
        
        return ChatPromptTemplate.from_messages([
            ("system", full_system_message),
            MessagesPlaceholder(variable_name="chat_history"),
            ("human", "{input}\n\n(Instruction: If a phone number is present above, trigger the callback tool now.)"), 
            MessagesPlaceholder(variable_name="agent_scratchpad"),
        ])

    def _init_agent_executor(self):
        """Initializes the AgentExecutor wrapped with message history."""
        dynamic_prompt = self.assemble_full_prompt()
        agent = create_openai_tools_agent(self.llm, self.tools, dynamic_prompt)
        
        executor = AgentExecutor(
            agent=agent, 
            tools=self.tools, 
            verbose=True,
            handle_parsing_errors=True # Added to handle LLM tool-calling format errors
        )

        # Configurable history factory
        self.agent_with_chat_history = RunnableWithMessageHistory(
            executor,
            self._get_session_history,
            input_messages_key="input",
            history_messages_key="chat_history",
            history_factory_config=[
                ConfigurableFieldSpec(
                    id="session_id",
                    annotation=str,
                    name="Session ID",
                    description="Unique identifier for the session.",
                    default="default_user",
                    is_shared=True,
                ),
            ],
        )

    def _get_session_history(self, session_id: str):
        """Retrieves or creates chat history for a given session."""
        if session_id not in self.session_history:
            self.session_history[session_id] = ChatMessageHistory()
        return self.session_history[session_id]

    def _execute_agent_logic(self, user_input: str, session_id: str = "default_user"):
        """
        Internal execution logic: handles guardrails, execution, and post-processing.
        Replaces the old .run() method.
        """
        # 1. GUARDRAIL: Length check
        if len(user_input) > 500:
            return {"output": "Error: Input too long."}

        current_feedback = self.session_feedback.get(session_id, "Standard approach.")

        # 2. EXECUTION: Use RAW user_input so tools can see phone numbers/IDs
        response = self.agent_with_chat_history.invoke(
            {"input": user_input, "session_feedback": current_feedback},
            config={"configurable": {"session_id": session_id}}
        )
        
        # 3. POST-PROCESSING: Scrub the output to prevent PII leaks in final response
        response['output'] = self.scrub_pii(response['output'])
        
        return response

    def ask(self, query: str, session_id: str = "default_user") -> str:
        """Public API method to get a string response."""
        result = self._execute_agent_logic(query, session_id)
        return result.get('output', "I'm sorry, I encountered an error processing that.")

    def update_feedback(self, session_id: str, feedback_text: str):
        """Updates session feedback and re-initializes the executor to refresh the prompt."""
        self.session_feedback[session_id] = feedback_text
        self._init_agent_executor()
