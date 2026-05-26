import ollama
import sys

# --- CONFIGURATION ---
MODEL_ID = "llama3" 

# --- THE LOGIC ---

def run_the_wormhole(task_description):
    """
    The Invisible Worker.
    """
    print(f"\n[SYSTEM] ??  Spinning up Worker...")
    
    messages = [
        {
            'role': 'system',
            'content': "You are a Python Expert. Write the code requested. Output ONLY code. No markdown. No explanations."
        },
        {
            'role': 'user',
            'content': f"Write code for: {task_description}"
        }
    ]
    
    print(f"[SYSTEM] ??  Worker is coding...")
    
    try:
        response = ollama.chat(model=MODEL_ID, messages=messages)
        # Handle response object correctly for v0.6+
        if hasattr(response, 'message'):
            draft_code = response.message.content
        else:
            draft_code = response['message']['content']
        
        print(f"[SYSTEM] ?  Worker finished.")
        return draft_code
        
    except Exception as e:
        return f"Worker crashed: {e}"

# --- THE LOOP ---

manager_history = [
    {
        'role': 'system',
        'content': "You are a Technical Project Manager. You receive raw code from your dev team. You must summarize what was done for the user clearly and professionally."
    }
]

print(f"--- LOCAL AI MANAGER ONLINE ({MODEL_ID}) ---")
print("Type 'exit' to quit.\n")

while True:
    try:
        user_input = input("YOU: ")
        if user_input.lower() in ["exit", "quit"]: 
            break
        
        manager_history.append({'role': 'user', 'content': user_input})
        
        print(f"[MANAGER] Processing...")
        
        # 1. Handoff to Worker
        worker_output = run_the_wormhole(user_input)
        
        # 2. Synthesis
        internal_update = (
            f"--- INTERNAL DEV TEAM UPDATE ---\n"
            f"Code generated:\n{worker_output}\n"
            f"--------------------------------\n"
            f"Explain this update to the user."
        )
        
        manager_history.append({'role': 'user', 'content': internal_update})
        
        # 3. Manager Response
        final_response = ollama.chat(model=MODEL_ID, messages=manager_history)
        
        # Robust attribute access
        if hasattr(final_response, 'message'):
            manager_reply = final_response.message.content
        else:
            manager_reply = final_response['message']['content']
        
        manager_history.append({'role': 'assistant', 'content': manager_reply})
        
        print(f"\nOLLAMA (Manager):\n{manager_reply}\n")
        print("-" * 50)
        
    except KeyboardInterrupt:
        print("\n[SYSTEM] Force Quit.")
        break
    except Exception as e:
        print(f"\n[ERROR] {e}")