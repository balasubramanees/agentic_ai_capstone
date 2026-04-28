import streamlit as st
from agents.banking_agent import BankingAgent

# Setup page title
st.title("🏦 ABC Bank Virtual Assistant")

# Use Session State to keep the agent alive across browser refreshes
if "agent" not in st.session_state:
    st.session_state.agent = BankingAgent()
    st.session_state.messages = []

# Display conversation bubbles
for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

# User types here
if user_query := st.chat_input("How can I help you?"):
    st.session_state.messages.append({"role": "user", "content": user_query})
    with st.chat_message("user"):
        st.markdown(user_query)

    with st.chat_message("assistant"):
        # This calls your existing logic
        response = st.session_state.agent.run(user_query, session_id="gui_session")
        st.markdown(response)
        st.session_state.messages.append({"role": "assistant", "content": response})
