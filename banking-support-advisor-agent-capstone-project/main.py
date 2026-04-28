import os
import sys
from dotenv import load_dotenv
from agents.banking_agent import BankingAgent

load_dotenv()

def check_environment():
    required_files = ["prompts/system_persona.txt", "prompts/feedback_guidance.txt"]
    missing = [f for f in required_files if not os.path.exists(f)]
    if missing:
        print(f"❌ Error: Missing files: {missing}")
        sys.exit(1)
    if not os.getenv("OPENAI_API_KEY"):
        print("❌ Error: OPENAI_API_KEY not found.")
        sys.exit(1)

def run_cli_chat():
    print("\n" + "="*50)
    print("🤖 ABC Bank Support Advisor Ready")
    print("Type 'exit' to end session.")
    print("="*50 + "\n")

    try:
        agent = BankingAgent()
    except Exception as e:
        print(f"❌ Initialization failed: {e}")
        return

    session_id = "terminal_user_session"

    while True:
        try:
            user_input = input("User: ").strip()

            if user_input.lower() in ['exit', 'quit']:
                # FEEDBACK COLLECTION BEFORE QUIT
                print("\n" + "-"*30)
                feedback = input("How can I improve my approach? (or press Enter to skip): ").strip()
                if feedback:
                    # Save for future sessions
                    with open("user_feedback_memory.txt", "a") as f:
                        f.write(f"- {feedback}\n")
                    # Update for this session (if we weren't quitting)
                    agent.update_feedback(session_id, feedback)
                    print("✅ Feedback saved. I will adapt next time!")
                
                print("Goodbye!")
                break

            if not user_input:
                continue

            response = agent.run(user_input, session_id=session_id)
            print(f"\nAgent: {response}\n" + "-"*30)

        except KeyboardInterrupt:
            print("\nSession ended.")
            break
        except Exception as e:
            print(f"⚠️ Error: {e}")

if __name__ == "__main__":
    check_environment()
    run_cli_chat()
