import streamlit as st
import os
import csv
import uuid
import pandas as pd
from datetime import datetime
from dotenv import load_dotenv
from agents.banking_agent import BankingAgent
from agents.base_agent import get_logger

# Load environment variables for Admin Credentials
load_dotenv()

# Setup page title
st.set_page_config(page_title="ABC Bank Assistant", page_icon="🏦", layout="wide")

# Initialize Session State
if "agent" not in st.session_state:
    st.session_state.agent = BankingAgent()
    st.session_state.messages = []
    st.session_state.unique_session_id = f"session_{uuid.uuid4().hex[:8]}"
    st.session_state.admin_logged_in = False

active_session_id = st.session_state.unique_session_id


# --- ADMIN DASHBOARD RENDERER ---
def render_admin_dashboard():
    st.title("🕵️ Admin Control Center")
    st.subheader("⚙️ Knowledge Management")
    col_sync, _ = st.columns([1, 2])
    with col_sync:
        if st.button("🔄 Sync Knowledge Base", help="Click after uploading new PDFs to update the AI's knowledge."):
            with st.spinner("Re-indexing PDFs... Please wait."):
                from tools.rag_tool import initialize_kb
                # Trigger the rebuild logic
                initialize_kb(force_refresh=True)
                st.success("✅ Knowledge base updated successfully!")
                # Optional: Refresh the agent's internal state
                st.rerun()

    st.markdown("---")
    st.info("Review customer callback leads and feedback records.")
    
    col1, col2 = st.columns(2)
    
    with col1:
        st.subheader("📞 Callback Leads")
        if os.path.exists("customer_callback.csv"):
            try:
                # Schema for leads
                df_leads = pd.read_csv(
                    "customer_callback.csv", 
                    names=['Timestamp', 'Session_ID', 'Name', 'Phone', 'Product'],
                    header=None,
                    on_bad_lines='skip', 
                    engine='python',
                    keep_default_na=False
                )
                
                df_leads = df_leads[df_leads['Product'].notna()]
                df_leads = df_leads[df_leads['Phone'] != 'Phone']
                df_leads = df_leads[df_leads['Session_ID'] != 'Phone_Number']

                if 'Name' in df_leads.columns:
                    df_leads = df_leads.drop(columns=['Name'])

                st.dataframe(
                    df_leads, 
                    use_container_width=True, 
                    hide_index=True,
                    column_config={
                        "Session_ID": "Session ID",
                        "Product": "Product/Reason"
                    }
                )
            except Exception as e:
                st.error(f"Error loading leads: {e}")
        else:
            st.write("No callback leads found.")

    with col2:
        st.subheader("💬 User Feedback")
        if os.path.exists("user_feedback_memory.csv"):
            try:
                # FIX: Explicitly handle CSV quoting and headers
                df_feedback = pd.read_csv(
                    "user_feedback_memory.csv", 
                    on_bad_lines='skip', 
                    engine='python',
                    quoting=csv.QUOTE_MINIMAL
                )
                st.dataframe(df_feedback, use_container_width=True, hide_index=True)
            except Exception as e:
                st.error(f"Error loading feedback: {e}")
        else:
            st.write("No feedback found.")

# --- SIDEBAR LOGIC ---
with st.sidebar:
    st.title("🏦 ABC Bank")
    
    # 1. ADMIN LOGIN SECTION
    st.header("Admin Access")
    if not st.session_state.admin_logged_in:
        with st.expander("🔐 Login to Dashboard"):
            user_input = st.text_input("Username")
            pass_input = st.text_input("Password", type="password")
            if st.button("Login"):
                if user_input == os.getenv("ADMIN_USERNAME") and pass_input == os.getenv("ADMIN_PASSWORD"):
                    st.session_state.admin_logged_in = True
                    st.success("Logged in successfully!")
                    st.rerun()
                else:
                    st.error("Invalid Username or Password")
    else:
        st.success("Admin Session Active")
        if st.button("Logout Admin"):
            st.session_state.admin_logged_in = False
            st.rerun()

    st.markdown("---")
    
    # 2. FEEDBACK SECTION (Fixed Indentation and Key Sync)
    st.subheader("Your Feedback")
    with st.form("feedback_form", clear_on_submit=True):
        feedback = st.text_area("How can I improve my approach?", placeholder="e.g. Speak more formally...")
        submit_feedback = st.form_submit_button("Save Feedback")
        
        if submit_feedback and feedback:
            logger = get_logger("app")
            try:
                timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                csv_path = "user_feedback_memory.csv"
                file_exists = os.path.isfile(csv_path)
                
                with open(csv_path, "a", newline="", encoding="utf-8") as f:
                    # FIX: Handle commas in feedback securely
                    writer = csv.writer(f, quoting=csv.QUOTE_MINIMAL)
                    
                    # FIX: Sync header name 'SessionID' with banking_agent.py reader
                    if not file_exists:
                        writer.writerow(["Timestamp", "SessionID", "Feedback"])
                    writer.writerow([timestamp, active_session_id, feedback])
                
                # Update the agent's memory for the current session immediately
                st.session_state.agent.update_feedback(active_session_id, feedback)
                st.success("✅ Style preferences saved!")
            except Exception as e:
                logger.error("Error saving feedback", exc_info=True)
                st.error(f"Error: {e}")

    # 3. SESSION CONTROL
    st.markdown("---")
    if st.button("End Session & Exit"):
        for key in list(st.session_state.keys()):
            del st.session_state[key]
        st.rerun()

# --- MAIN UI LOGIC ---
if st.session_state.admin_logged_in:
    render_admin_dashboard()
else:
    # Display Chat interface
    st.title("🏦 ABC Bank Virtual Assistant")
    
    for msg in st.session_state.messages:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])

    if user_query := st.chat_input("How can I help you?"):
        if user_query.lower() in ['exit', 'quit']:
            st.info("Please use the 'End Session' button in the sidebar.")
            st.stop()

        st.session_state.messages.append({"role": "user", "content": user_query})
        with st.chat_message("user"):
            st.markdown(user_query)

        with st.chat_message("assistant"):
            # Ensure the agent runs with the registered session ID
            response = st.session_state.agent.run(user_query, session_id=active_session_id)
            st.markdown(response)
            st.session_state.messages.append({"role": "assistant", "content": response})
