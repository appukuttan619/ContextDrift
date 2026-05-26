import google.generativeai as genai
import os

# 1. SETUP: Get your API Key
# os.environ["GOOGLE_API_KEY"] = "YOUR_ACTUAL_KEY_HERE"
genai.configure(api_key=os.environ["AIzaSyDv3N0Tj0Atlae4H7TNz6vEQBXK8_HuG4o"])

# 2. THE ARCHITECTURE: Define the Roles

# THE MANAGER (The Face)
# It handles the user, understands the goal, but DOES NOT do the heavy lifting.
manager_model = genai.GenerativeModel(
    model_name="gemini-1.5-flash", # Fast, efficient for orchestration
    system_instruction="""
    You are a Senior Project Manager.
    Your goal is to understand the user's request and delegate complex technical tasks to your engineering team.
    You DO NOT write code yourself. You explain the plan to the user and present the FINAL result.
    """
)

# THE WORKER (The Hands)
# It is a specialized coder. It lives in the "Wormhole".
worker_model = genai.GenerativeModel(
    model_name="gemini-1.5-pro", # Smarter, better at complex logic/coding
    system_instruction="""
    You are a Senior Python Engineer.
    You write clean, efficient code. 
    You self-correct if your code has errors.
    Output ONLY the code and a brief explanation.
    """
)

# Initialize the Main Chat (The User's Window)
manager_chat = manager_model.start_chat(history=[])

def run_the_wormhole(task_description):
    """
    This is the INVISIBLE PROCESS.
    The User never sees this function running.
    The Manager never sees the intermediate failures here.
    """
    print(f"\n[SYSTEM] Spinning up Worker for task: {task_description[:50]}...")
    
    # Start a FRESH chat for the worker. 
    # This is the key: It has ZERO memory of previous tasks or the user's chat.
    worker_chat = worker_model.start_chat(history=[])
    
    # Step 1: Attempt the task
    response = worker_chat.send_message(f"Task: {task_description}")
    draft_code = response.text
    
    # Step 2: The "Self-Correction" Loop (The 50 prompts you mentioned)
    # We simulate a "Review" or "Test" here.
    # In a real app, you would actually RUN the code and capture stderr.
    
    # Let's force a 'correction' to prove the point
    print("[SYSTEM] Worker is refining the code (User sees nothing)...")
    refinement = worker_chat.send_message("Review your code. Ensure it handles edge case X.")
    final_code = refinement.text
    
    print("[SYSTEM] Worker finished. Killing Worker instance.")
    return final_code

# 3. THE RUNTIME LOOP

while True:
    user_input = input("\nUSER: ")
    if user_input.lower() in ["exit", "quit"]: break
    
    # A. The Manager hears the user
    # We pause here to determine if we need the wormhole.
    # For this demo, let's assume EVERY request needs the worker.
    
    print("[MANAGER] Thinking...")
    
    # B. The Handoff
    # The Manager creates a task for the worker
    # Note: In a real app, the Manager decides this via a tool call or logic
    worker_result = run_the_wormhole(user_input)
    
    # C. The Synthesis
    # The Manager takes the CLEAN result and presents it.
    # It does NOT see the "Review your code" message from the wormhole.
    final_response = manager_chat.send_message(
        f"User asked: {user_input}\n\n"
        f"Here is the finished result from the engineering team:\n{worker_result}\n\n"
        f"Present this to the user nicely."
    )
    
    print(f"\nGEMINI (Manager): {final_response.text}")
    
    # DEBUG: Proof that Manager memory is clean
    # print(f"\n[DEBUG] Manager History Length: {len(manager_chat.history)}")
