import os
import re
from agents.base_agent import BaseBankingAgent, get_logger, session_context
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
        # Initialize base class (BaseBankingAgent handles LLM and Logging setup)
        super().__init__(agent_name="BankingAgent")
        
        # FIX: Initialize this attribute so assemble_full_prompt doesn't crash on startup
        self.active_session_now = "default_user" 
        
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
        """Builds the dynamic system prompt with memory and safety rules.
        "- When calling 'schedule_customer_callback', ALWAYS pass the current session's feedback ID to the 'session_id' parameter."""
        # Restored load_prompt call (inherited from BaseBankingAgent)
        system_persona = self.load_prompt("system_persona.txt")
        
        user_memory = ""
       
        # This handles the CSV quoting and ensures commas don't break the persona logic
        csv_path = "user_feedback_memory.csv"
        if os.path.exists(csv_path):
            try:
                import pandas as pd
                # Read the CSV safely, skipping any malformed lines
                df_fb = pd.read_csv(
                    csv_path, 
                    names=['Timestamp', 'SessionID', 'Feedback'], 
                    header=0, 
                    on_bad_lines='skip', 
                    engine='python'
                )
                if not df_fb.empty and 'Feedback' in df_fb.columns:
                    user_specific_df = df_fb[df_fb['SessionID'] == self.active_session_now]
                    if not user_specific_df.empty:
                        # Retrieve the last 5 feedback entries for this specific user
                        past_feedbacks = user_specific_df['Feedback'].tail(5).astype(str).tolist()
                        user_memory = "\n".join([f"- {fb}" for fb in past_feedbacks])
            except Exception as e:
                # Fallback to empty memory if the file is being written to or is unreadable
                self.logger.error(f"Error loading feedback memory for prompt: {e}")

        # Retrieve current feedback for the session if available
        session_fb_adjustment = self.session_feedback.get(self.active_session_now, "None provided yet.")

        full_system_message = (
            f"{system_persona}\n\n"
            "CRITICAL: Be extremely concise.\n"
            f"USER STYLE PREFERENCES:\n{user_memory}\n"
            f"CURRENT SESSION ADJUSTMENTS:\n{session_fb_adjustment}\n\n"  
            "⚠️ MANDATORY SAFETY RULES:\n"
            "- Only call the 'schedule_customer_callback' tool if the user HAS EXPLICITLY PROVIDED a 10-digit phone number in the conversation.\n"
            "- Do not validate the digits yourself, but ensure a number is present before triggering the tool.\n"
            "- If the user asks for a callback or an account opening but did not provide their number, DO NOT trigger the tool. Instead, reply politely and ask them: 'Sure, what is the best mobile number to reach you on?'"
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
        
        # The executor needs to handle the propagation of the config
        executor = AgentExecutor(
            agent=agent, 
            tools=self.tools, 
            verbose=True, 
            handle_parsing_errors=True
        )

        self.agent_with_chat_history = RunnableWithMessageHistory(
            executor,
            self._get_session_history,
            input_messages_key="input",
            history_messages_key="chat_history",
            history_factory_config=[
                ConfigurableFieldSpec(
                    id="active_session_id", # This ID must be unique
                    annotation=str,
                    name="Session ID",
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
        """Executes agent logic and ensures PII scrubbing."""
        self.active_session_now = session_id 
        token = session_context.set(session_id)
        
        try:
            current_feedback = self.session_feedback.get(session_id, "")
            
            # MANDATORY FIX: Pass the config dictionary as the SECOND positional argument.
            # The key 'active_session_id' must match the FieldSpec ID exactly.
            response = self.agent_with_chat_history.invoke(
                {
                    "input": user_input, 
                    "session_feedback": current_feedback
                },
                {
                    "configurable": {"active_session_id": session_id}
                }
            )
            
            if isinstance(response, dict) and 'output' in response:
                response['output'] = self.scrub_pii(response.get('output', ""))
                
            return response

        finally:
            session_context.reset(token)



    def ask(self, query: str, session_id: str = "default_user") -> str:
        """
        Public API method. 
        Calls self.run() from the Base class to ensure PII guardrails 
        and the 'No Transaction' warning trigger.
        """
        return self.run(query, session_id)

    def update_feedback(self, session_id: str, feedback_text: str):
        """Updates the agent's memory and refreshes the executor."""
        # Update the local session memory dictionary
        self.session_feedback[session_id] = feedback_text
        
        # FIX: Re-initialize the agent to inject new feedback into the system prompt
        self._init_agent_executor()
        
        # Verify the file is read during the next assemble_full_prompt call
        self.logger.info(f"Feedback updated for session {session_id}: {feedback_text}")
