from google import genai
import time

# --- CONFIGURATION ---
# 1. Paste your key here directly for now (Simplest way to start)
MY_API_KEY = "AIzaSyCwBp4kyBu-G16RjcWmo0cP268QsEHnzo4"

# 2. Initialize the Client (This replaces genai.configure)
client = genai.Client(api_key=MY_API_KEY)

# --- THE LOGIC ---

def run_the_wormhole(task_description):
    """
    The Invisible Worker.
    New SDK Syntax: client.chats.create()
    """
    print(f"\n[SYSTEM] ⚙️  Spinning up background Worker...")
    
    # START FRESH: New chat session for the worker
    worker_chat = client.chats.create(
      model="gemini-2.0-flash-lite-001", # Use the latest flash model
        config={
            "system_instruction": "You are a Python Expert. Write the code requested. Output ONLY code."
        }
    )
    
    # Step 1: Draft the code
    print(f"[SYSTEM] 📝  Worker is drafting code for: {task_description}...")
    response_1 = worker_chat.send_message(f"Write Python code for: {task_description}")
    draft_code = response_1.text
    
    # Step 2: Self-Correction
    print(f"[SYSTEM] 🕵️  Worker is reviewing its own code...")
    time.sleep(1) 
    response_2 = worker_chat.send_message("Review that code. Fix bugs if any. Output final version.")
    
    final_result = response_2.text
    print(f"[SYSTEM] ✅  Worker finished. Terminating instance.")
    
    return final_result

# --- THE LOOP ---

# Initialize Manager Chat (Persists for the whole session)
manager_chat = client.chats.create(
    model="gemini-2.0-flash-lite-001",    config={
        "system_instruction": "You are a Technical Project Manager. Summarize the dev team's work for the user."
    }
)

print("--- AI MANAGER SYSTEM ONLINE (NEW SDK) ---")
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
        
        print(f"\nGEMINI (Manager):\n{final_response.text}\n")
        print("-" * 50)
        
    except Exception as e:
        print(f"\n[ERROR] Something broke: {e}")
