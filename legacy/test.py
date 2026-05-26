from google import genai
from google.genai import types
import time
import os

# --- CONFIGURATION ---
MY_API_KEY = "AIzaSyCwBp4kyBu-G16RjcWmo0cP268QsEHnzo4"

if "PASTE" in MY_API_KEY:
    print("ERROR: Paste your key!")
    exit()

client = genai.Client(api_key=MY_API_KEY)

# Using 'Lite' for speed, but limits still apply to your Key.
MODEL_ID = "gemini-2.0-flash-lite-001" 

# --- THE LOGIC ---

def safe_send_message(chat_session, message):
    """
    If we hit a limit, we wait 20 seconds and try again.
    """
    max_retries = 3
    # INCREASED DELAY: If we hit a limit, we wait a LONG time.
    retry_delay = 20 

    for attempt in range(max_retries):
        try:
            return chat_session.send_message(message)
        except Exception as e:
            if "429" in str(e) or "RESOURCE_EXHAUSTED" in str(e):
                print(f"\n[SYSTEM] ⚠️  Speed Limit Hit. Cooling down for {retry_delay}s...")
                time.sleep(retry_delay)
                retry_delay += 10 # Wait even longer next time
            else:
                raise e
    raise Exception("API Limit Reached. Try again in 1 hour.")

def run_the_wormhole(task_description):
    print(f"\n[SYSTEM] ⚙️  Spinning up Worker...")
    
    worker_chat = client.chats.create(
        model=MODEL_ID, 
        config=types.GenerateContentConfig(
            # OPTIMIZATION: We tell the model to "Review" inside the system prompt
            # This saves us an entire API call.
            system_instruction="You are a Python Expert. You must internalize the drafting and reviewing process. Output ONLY the final, bug-free code. No markdown, no explanations."
        )
    )
    
    # ONE SHOT: We do the task in a single request
    print(f"[SYSTEM] 📝  Worker is coding (Drafting + Reviewing in one pass)...")
    response = safe_send_message(worker_chat, f"Task: {task_description}")
    
    print(f"[SYSTEM] ✅  Worker finished.")
    return response.text

# --- THE LOOP ---

manager_chat = client.chats.create(
    model=MODEL_ID,
    config=types.GenerateContentConfig(
        system_instruction="You are a Project Manager. Summarize the technical work for the user."
    )
)

print(f"--- AI MANAGER ONLINE (FREE TIER MODE) ---")
print("Type 'exit' to quit.\n")

while True:
    try:
        user_input = input("YOU: ")
        if user_input.lower() in ["exit", "quit"]: 
            break
        
        print(f"[MANAGER] Processing...")
        
        # 1. Run the Worker
        worker_output = run_the_wormhole(user_input)
        
        # THROTTLE: Forced wait to protect your account
        print("[SYSTEM] ⏳ Cooling down for 10s to avoid rate limits...")
        time.sleep(10)
        
        # 2. Run the Manager Summary
        final_response = safe_send_message(manager_chat, 
            f"User request: {user_input}\nDev Team Output:\n{worker_output}\nSummarize this."
        )
        
        print(f"\nGEMINI (Manager):\n{final_response.text}\n")
        print("-" * 50)
        
    except Exception as e:
        print(f"\n[ERROR] {e}")
