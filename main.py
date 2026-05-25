import os
import sys
import time
from llm_client import LLMClient

# --- CONFIGURATION ---
# Default API key provided by the user
MY_API_KEY = "AIzaSyBpxo3aTP2EglSeihClp7Wus0ip7UR-TzA"

if MY_API_KEY and not os.environ.get("GEMINI_API_KEY") and not os.environ.get("GOOGLE_API_KEY"):
    os.environ["GEMINI_API_KEY"] = MY_API_KEY

gemini_key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")

# Initialize our unified client which automatically detects working API keys
# and falls back to Ollama if no keys are found or if they are invalid/leaked.
client = LLMClient()

def run_the_wormhole(task_description):
    """
    The Invisible Worker.
    Spins up a state-free, fresh chat session for each targeted task (the "Wormhole")
    to guarantee that no conversational or token context drift occurs.
    """
    print(f"\n[SYSTEM] ⚙️  Spinning up background Worker ({client.provider.upper()} - {client.model})...")
    
    # START FRESH: New chat session for the worker
    worker_chat = client.create_chat(
        system_instruction="You are a Python Expert. Write the code requested. Output ONLY code. No explanations, no markdown blocks."
    )
    
    # Step 1: Draft the code
    print(f"[SYSTEM] 📝  Worker is drafting code for: {task_description}...")
    draft_code = worker_chat.send_message(f"Write Python code for: {task_description}")
    
    # Step 2: Self-Correction
    print(f"[SYSTEM] 🕵️  Worker is reviewing its own code...")
    time.sleep(1) 
    final_result = worker_chat.send_message("Review that code. Fix bugs if any. Output the final correct version.")
    
    print(f"[SYSTEM] ✅  Worker finished. Terminating instance.")
    return final_result

# Initialize Manager Chat (Persists for the whole session)
manager_chat = client.create_chat(
    system_instruction="You are a Technical Project Manager. Summarize the dev team's work for the user."
)

if client.provider == "gemini":
    print(f"\n--- AI MANAGER SYSTEM ONLINE (GEMINI: {client.model}) ---")
else:
    print(f"\n--- AI MANAGER SYSTEM ONLINE (LOCAL OLLAMA: {client.model}) ---")
    if not gemini_key:
        print("[NOTICE] Running on local Ollama fallback because GEMINI_API_KEY was not set or was invalid/leaked.")
        print("To use Google Gemini, set the environment variable: export GEMINI_API_KEY='your-key'\n")

print("Type 'exit' to quit.\n")

while True:
    try:
        user_input = input("YOU: ")
        if user_input.lower() in ["exit", "quit"]: 
            break
        
        print(f"[MANAGER] I'm on it. Let me ask the dev team...")

        # The Handoff
        worker_output = run_the_wormhole(user_input)
        
        # The Synthesis
        final_response = manager_chat.send_message(
            f"The user asked for: '{user_input}'.\n"
            f"Here is the code your dev team wrote:\n{worker_output}\n"
            f"Present this to the user nicely."
        )
        
        print(f"\nGEMINI (Manager):\n{final_response}\n")
        print("-" * 50)
        
    except Exception as e:
        print(f"\n[ERROR] Something broke: {e}")
