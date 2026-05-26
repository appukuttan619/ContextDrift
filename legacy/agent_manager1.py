import ollama
import sys
import json

# --- CONFIGURATION ---
MODEL_ID = "llama3" # Ensure you have run: ollama pull llama3

# --- THE LOGIC ---

def generate_plan(user_request):
    """
    Phase 1: The Architect.
    Breaks a vague request into specific, executable steps.
    """
    print(f"\n[SYSTEM] 🧠  Analyzing request and generating a plan...")
    
    messages = [
        {
            'role': 'system', 
            'content': (
                "You are a Senior Architect. Break the user's request into a logical, numbered list of technical steps. "
                "Output ONLY a JSON array of strings. Example: "
                "[\"Create HTML structure\", \"Write CSS styles\", \"Write JavaScript logic\"]"
            )
        },
        {'role': 'user', 'content': f"Request: {user_request}"}
    ]
    
    try:
        response = ollama.chat(model=MODEL_ID, messages=messages)
        content = response['message']['content']
        
        # Clean up potential markdown formatting to get raw JSON
        content = content.replace("```json", "").replace("```", "").strip()
        
        plan = json.loads(content)
        print(f"[SYSTEM] 📋  Plan created: {len(plan)} steps.")
        return plan
    except Exception as e:
        print(f"[ERROR] Failed to generate plan. Fallback to single step. Error: {e}")
        return [user_request] # Fallback: Just do it as one step

def run_worker_step(step_instruction, project_context):
    """
    Phase 2: The Builder.
    Executes a SINGLE step, but knows about the previous work (project_context).
    """
    print(f"[SYSTEM] 🔨  Executing Step: {step_instruction}...")
    
    # We feed the Worker the history of what has been built so far
    context_str = "\n".join([f"--- PREVIOUS OUTPUT ({k}) ---\n{v}" for k, v in project_context.items()])
    
    messages = [
        {
            'role': 'system',
            'content': "You are a Python Expert. Output ONLY code/text for the current step. Do not explain."
        },
        {
            'role': 'user',
            'content': f"CONTEXT SO FAR:\n{context_str}\n\nCURRENT TASK: {step_instruction}"
        }
    ]
    
    response = ollama.chat(model=MODEL_ID, messages=messages)
    return response['message']['content']

# --- THE MAIN LOOP ---

print(f"--- AUTONOMOUS AGENT ONLINE ({MODEL_ID}) ---")
print("Type 'exit' to quit.\n")

# Manager Memory (Persists across user turns)
manager_history = []

while True:
    try:
        user_input = input("YOU: ")
        if user_input.lower() in ["exit", "quit"]: 
            break
        
        print(f"[MANAGER] Request received. Thinking...")
        
        # 1. PLAN: Break it down
        plan = generate_plan(user_input)
        
        # 2. EXECUTE: The Loop
        # 'project_context' holds the results of each step (The "Context Board")
        project_context = {} 
        
        for i, step in enumerate(plan):
            print(f"[SYSTEM] ⏳  Step {i+1}/{len(plan)}...")
            
            # Run the worker for this specific step
            result = run_worker_step(step, project_context)
            
            # Store result so the next step can see it
            project_context[f"Step_{i+1}_{step}"] = result
            
        print(f"[SYSTEM] ✅  All steps completed.")
        
        # 3. SUMMARIZE: The Manager presents the final package
        # We combine all results into one big text block for the Manager
        full_report = "\n\n".join([f"### {k}\n{v}" for k, v in project_context.items()])
        
        summary_prompt = (
            f"User Request: {user_input}\n\n"
            f"Here is the work completed by the autonomous steps:\n"
            f"{full_report}\n\n"
            f"Summarize this work for the user and present the final solution clearly."
        )
        
        manager_history.append({'role': 'user', 'content': summary_prompt})
        
        print("[MANAGER] Generating final report...")
        final_response = ollama.chat(model=MODEL_ID, messages=manager_history)
        manager_reply = final_response['message']['content']
        
        manager_history.append({'role': 'assistant', 'content': manager_reply})
        
        print(f"\nOLLAMA (Manager):\n{manager_reply}\n")
        print("-" * 50)
        
    except KeyboardInterrupt:
        print("\n[SYSTEM] Force Quit.")
        break
    except Exception as e:
        print(f"\n[ERROR] {e}")