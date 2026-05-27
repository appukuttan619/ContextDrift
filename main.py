import os
import sys
import time
import json
from wormhole_pm.llm_client import LLMClient

# --- CONFIGURATION ---
# Default API key provided by the user
MY_API_KEY = "AIzaSyBpxo3aTP2EglSeihClp7Wus0ip7UR-TzA"

if MY_API_KEY and not os.environ.get("GEMINI_API_KEY") and not os.environ.get("GOOGLE_API_KEY"):
    os.environ["GEMINI_API_KEY"] = MY_API_KEY

gemini_key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")

# Initialize our unified client which automatically detects working API keys
# and falls back to Ollama if no keys are found or if they are invalid/leaked.
client = LLMClient()

# --- STATES ---
class ChatState:
    MANAGER = "manager"
    SPECIALIST = "specialist"

# --- SYSTEM INSTRUCTIONS ---
MANAGER_SYSTEM_INSTRUCTION = (
    "You are a Technical Project Manager and Software Architect chatbot.\n"
    "Your role is to help the user design and build software systems. You communicate strictly via JSON.\n\n"
    "When the user initiates a request to build a new software application or feature (e.g., 'Let's build X', 'I want to build a website', etc.), you must set 'is_project_initiation' to true and generate a clear, step-by-step roadmap of milestones (usually 3-5 steps, e.g. Login, Dashboard, Cart).\n\n"
    "When the user is just chatting normally, asking general questions, or if you are transitioning between steps, keep 'is_project_initiation' as false.\n\n"
    "CRITICAL: You must always respond with a valid raw JSON object matching this schema. Do not wrap in markdown code blocks. Do not return lists or other formats. Every field is mandatory.\n"
    "JSON Schema:\n"
    "{\n"
    "  \"is_project_initiation\": true or false,\n"
    "  \"project_name\": \"Name of the project being initiated (only if is_project_initiation is true, else empty string)\",\n"
    "  \"roadmap\": [\n"
    "    {\n"
    "      \"id\": 1,\n"
    "      \"title\": \"Name of Step (e.g. Login Module)\",\n"
    "      \"role\": \"Role of the Specialist to spawn (e.g. Login Expert)\",\n"
    "      \"description\": \"Brief description of what will be designed in this interactive step.\"\n"
    "    }\n"
    "  ] (only if is_project_initiation is true, else empty list),\n"
    "  \"response\": \"Your conversational response addressing the user. Explain the plan or welcome them to start requirements gathering for the first step.\"\n"
    "}\n\n"
    "EXAMPLES:\n"
    "User: \"Let's build a blogging app\"\n"
    "Response:\n"
    "{\n"
    "  \"is_project_initiation\": true,\n"
    "  \"project_name\": \"Blogging Platform\",\n"
    "  \"roadmap\": [\n"
    "    {\"id\": 1, \"title\": \"Database Layer\", \"role\": \"Database Architect\", \"description\": \"Design SQL schemas for posts, users, and comments.\"},\n"
    "    {\"id\": 2, \"title\": \"CRUD API Backend\", \"role\": \"Backend Developer\", \"description\": \"Create REST API endpoints to manage posts and users.\"},\n"
    "    {\"id\": 3, \"title\": \"Frontend UI\", \"role\": \"Frontend Developer\", \"description\": \"Design a clean landing page and post editor.\"}\n"
    "  ],\n"
    "  \"response\": \"Excellent choice! A blogging platform is a classic project. I have planned a 3-step roadmap. Let's start with Step 1: Database Layer! I am spinning up our Database Architect to work on this with you.\"\n"
    "}\n\n"
    "User: \"How are you doing today?\"\n"
    "Response:\n"
    "{\n"
    "  \"is_project_initiation\": false,\n"
    "  \"project_name\": \"\",\n"
    "  \"roadmap\": [],\n"
    "  \"response\": \"Hello! I am doing great, ready to help you plan or build software today.\"\n"
    "}"
)

def make_specialist_instruction(role, title, description, project_name):
    return (
        f"You are a Senior Software Specialist acting as the {role}.\n"
        f"Your active task is to build the '{title}' (Description: {description}) as part of the '{project_name}' project.\n"
        f"You are chatting directly with the user. Your job is to:\n"
        f"1. Ask clarifying questions, discuss design patterns, database schemas, and architectural preferences.\n"
        f"2. Write complete, high-quality, bug-free Python/JavaScript source code in standard markdown code blocks when requested.\n"
        f"3. Be extremely interactive, professional, helpful, and concise.\n"
        f"4. CRITICAL: When the user confirms they are satisfied and the '{title}' is fully completed, you must conclude your final message with the exact tag `[REPORT: DONE]` so the Master Agent knows the step is finished."
    )

# --- UTILS ---
def parse_manager_response(response_text):
    try:
        clean_text = response_text.replace("```json", "").replace("```", "").strip()
        data = json.loads(clean_text)
        if isinstance(data, list):
            # Fallback if the model returned a list instead of a dict schema
            return {
                "is_project_initiation": False,
                "response": "Here is the proposed outline:\n" + json.dumps(data, indent=2)
            }
        return data
    except Exception:
        return {
            "is_project_initiation": False,
            "response": response_text
        }

# --- INITIALIZATION ---
manager_chat = client.create_chat(system_instruction=MANAGER_SYSTEM_INSTRUCTION, domain="planning")

current_state = ChatState.MANAGER
project_name = ""
roadmap = []
current_step_index = 0
active_specialist_chat = None
active_specialist_role = ""

# --- BOOT BANNER ---
if client.provider == "gemini":
    print(f"\n--- INTERACTIVE COLLABORATIVE PM ONLINE (GEMINI: {client.model}) ---")
else:
    print(f"\n--- INTERACTIVE COLLABORATIVE PM ONLINE (LOCAL OLLAMA: {client.model}) ---")
    if not gemini_key:
        print("[NOTICE] Running on local Ollama fallback because GEMINI_API_KEY was not set or was invalid/leaked.")
        print("To use Google Gemini, set the environment variable: export GEMINI_API_KEY='your-key'\n")

print("Let's build something together! Type your message to begin.")
print("Type 'exit' to quit.\n")

# --- CHAT LOOP ---
while True:
    try:
        # Format prompt based on state
        if current_state == ChatState.SPECIALIST:
            prompt_label = f"[{active_specialist_role}] YOU: "
        else:
            prompt_label = "YOU: "

        user_input = input(prompt_label).strip()
        if not user_input:
            continue

        if user_input.lower() in ["exit", "quit"]: 
            break

        # ----------------------------------------------------
        # STATE: MANAGER
        # ----------------------------------------------------
        if current_state == ChatState.MANAGER:
            print(f"[MANAGER] Processing...")
            raw_response = manager_chat.send_message(user_input, json_mode=True)
            print(f"[DEBUG] Raw response: {raw_response}")
            parsed = parse_manager_response(raw_response)
            print(f"[DEBUG] Parsed response: {parsed}")

            if parsed.get("is_project_initiation"):
                # Initialize roadmap and switch state
                project_name = parsed.get("project_name", "New Project")
                roadmap = parsed.get("roadmap", [])
                current_step_index = 0

                if roadmap:
                    current_state = ChatState.SPECIALIST
                    step = roadmap[current_step_index]
                    active_specialist_role = step["role"]
                    
                    # Determine domain based on role keyword
                    role_lower = step["role"].lower()
                    spec_domain = "default"
                    if any(kw in role_lower for kw in ["login", "auth", "security", "crypt"]):
                        spec_domain = "security"
                    elif any(kw in role_lower for kw in ["db", "database", "sql", "schema", "back", "server", "api", "logic", "front", "web", "ui", "ux", "client", "code", "dev"]):
                        spec_domain = "coding"
                    elif any(kw in role_lower for kw in ["test", "qa", "assert", "verify"]):
                        spec_domain = "testing"
                    elif any(kw in role_lower for kw in ["plan", "manager", "pm", "architect"]):
                        spec_domain = "planning"

                    active_specialist_chat = client.create_chat(system_instruction=spec_instruction, domain=spec_domain)
                    
                    print(f"\nGEMINI (Manager):\n{parsed.get('response')}\n")
                    print("=" * 50)
                    print(f"[SYSTEM] Spun up {active_specialist_role} for Step 1: {step['title']}")
                    print("=" * 50)
                else:
                    print(f"\nGEMINI (Manager):\n{parsed.get('response')}\n")
            else:
                print(f"\nGEMINI (Manager):\n{parsed.get('response')}\n")

        # ----------------------------------------------------
        # STATE: SPECIALIST
        # ----------------------------------------------------
        elif current_state == ChatState.SPECIALIST:
            step = roadmap[current_step_index]
            
            # Check if user forced transition
            if user_input.lower() in ["done", "next", "complete"]:
                print(f"\n[SYSTEM] User requested step completion. Reporting back to Manager...")
                specialist_response = "[REPORT: DONE] User has marked this step as complete."
            else:
                print(f"[{active_specialist_role}] Thinking...")
                specialist_response = active_specialist_chat.send_message(user_input)
                print(f"\n{active_specialist_role}:\n{specialist_response}\n")

            # Check for completion handshake
            if "[REPORT: DONE]" in specialist_response or "REPORT: DONE" in specialist_response:
                # Milestone finished! Move to next
                current_step_index += 1
                
                if current_step_index < len(roadmap):
                    next_step = roadmap[current_step_index]
                    active_specialist_role = next_step["role"]
                    
                    # Determine domain based on role keyword
                    role_lower = next_step["role"].lower()
                    spec_domain = "default"
                    if any(kw in role_lower for kw in ["login", "auth", "security", "crypt"]):
                        spec_domain = "security"
                    elif any(kw in role_lower for kw in ["db", "database", "sql", "schema", "back", "server", "api", "logic", "front", "web", "ui", "ux", "client", "code", "dev"]):
                        spec_domain = "coding"
                    elif any(kw in role_lower for kw in ["test", "qa", "assert", "verify"]):
                        spec_domain = "testing"
                    elif any(kw in role_lower for kw in ["plan", "manager", "pm", "architect"]):
                        spec_domain = "planning"

                    active_specialist_chat = client.create_chat(system_instruction=spec_instruction, domain=spec_domain)

                    # Update Manager about the transition
                    transition_prompt = (
                        f"SYSTEM UPDATE: The specialist has successfully finalized the '{step['title']}' milestone!\n"
                        f"We are now moving to the next milestone: '{next_step['title']}' (Role: {next_step['role']}).\n"
                        f"Please summarize the accomplishment on '{step['title']}' and welcome the user to the next stage in your 'response' field. "
                        f"Keep is_project_initiation as false."
                    )
                    print(f"[MANAGER] Updating project roadmap...")
                    raw_response = manager_chat.send_message(transition_prompt, json_mode=True)
                    parsed = parse_manager_response(raw_response)

                    print("=" * 50)
                    print(f"GEMINI (Manager):\n{parsed.get('response')}\n")
                    print("=" * 50)
                    print(f"[SYSTEM] Spun up {active_specialist_role} for Step {current_step_index + 1}: {next_step['title']}")
                    print("=" * 50)
                else:
                    # Entire project finished!
                    completion_prompt = (
                        f"SYSTEM UPDATE: All milestones for the '{project_name}' project have been successfully completed!\n"
                        f"Please write a celebratory final summary of the entire project's accomplishments in your 'response' field. "
                        f"Keep is_project_initiation as false."
                    )
                    print(f"[MANAGER] Finalizing project...")
                    raw_response = manager_chat.send_message(completion_prompt, json_mode=True)
                    parsed = parse_manager_response(raw_response)

                    print("=" * 50)
                    print(f"GEMINI (Manager) [PROJECT COMPLETED]:\n{parsed.get('response')}\n")
                    print("=" * 50)

                    # Reset to Manager State
                    current_state = ChatState.MANAGER
                    roadmap = []
                    current_step_index = 0
                    active_specialist_chat = None
                    active_specialist_role = ""

    except KeyboardInterrupt:
        print("\nExiting chat. Goodbye!")
        break
    except Exception as e:
        print(f"\n[ERROR] Something broke in the loop: {e}\n")
