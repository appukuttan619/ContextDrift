import os
import sys
import json
import logging
import shutil
import re
import time
from typing import Dict, Any, Optional, List
from fastapi import FastAPI, BackgroundTasks, HTTPException, Body
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.middleware.cors import CORSMiddleware

# Ensure root folder is in python path
current_dir = os.path.dirname(os.path.abspath(__file__))
if current_dir not in sys.path:
    sys.path.append(current_dir)

from wormhole_pm.llm_client import LLMClient
from wormhole_pm.orchestrator import MasterAgent
from wormhole_pm.utils import get_workspace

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

# Setup logging
log_file_path = os.path.join(current_dir, "wormhole_execution.log")
if os.path.exists(log_file_path):
    try:
        os.remove(log_file_path)
    except Exception:
        pass

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger("WormholePM.WebServer")

# File logger handler for terminal console in UI
file_handler = logging.FileHandler(log_file_path, encoding="utf-8")
file_handler.setFormatter(logging.Formatter("%(asctime)s - %(levelname)s - %(message)s"))
logging.getLogger("WormholePM").addHandler(file_handler)
logging.getLogger().addHandler(file_handler)

app = FastAPI(title="Wormhole PM Control Panel", version="1.0.0")

# Enable CORS for easy local access
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# --- GLOBAL PM STATE ---
class AppState:
    def __init__(self):
        self.client = LLMClient()
        self.workspace = get_workspace()
        self.master_agent = MasterAgent(self.client, self.workspace)
        
        # Chat REPL State
        self.manager_chat = None
        self.active_specialist_chat = None
        
        self.chat_state = "manager"  # 'manager' or 'specialist'
        self.current_session_id = ""
        self.project_name = ""
        self.project_goal = ""
        self.roadmap = []
        self.current_step_index = 0
        self.active_specialist_role = ""
        self.chat_history = []  # List of dicts for UI: {"role": "manager"/"specialist"/"user", "name": "...", "content": "..."}

    def serialize_session(self) -> Dict[str, Any]:
        return {
            "session_id": self.current_session_id,
            "project_name": self.project_name,
            "project_goal": self.project_goal,
            "chat_state": self.chat_state,
            "current_step_index": self.current_step_index,
            "active_specialist_role": self.active_specialist_role,
            "roadmap": self.roadmap,
            "chat_history": self.chat_history,
            "manager_chat_history": self.manager_chat.history if self.manager_chat else [],
            "specialist_chat_history": self.active_specialist_chat.history if self.active_specialist_chat else [],
            "updated_at": time.time()
        }

state = AppState()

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
    "      \"role\": \"Role of the Specialist to spawn (e.g. LoginSpecialist)\",\n"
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
    "    {\"id\": 1, \"title\": \"User Authentication\", \"role\": \"LoginSpecialist\", \"description\": \"Design user sign up, login, secure password hashing, and session management in auth.py.\"},\n"
    "    {\"id\": 2, \"title\": \"Blogging Dashboard\", \"role\": \"DashboardSpecialist\", \"description\": \"Create a main dashboard interface listing posts with search and delete options.\"},\n"
    "    {\"id\": 3, \"title\": \"Post Editor and Publishing\", \"role\": \"CatalogSpecialist\", \"description\": \"Design the writing workspace and listing pages with categories.\"}\n"
    "  ],\n"
    "  \"response\": \"Excellent choice! A blogging platform is a classic project. I have planned a 3-step feature-based roadmap. Let's start with Step 1: User Authentication! I am spinning up our LoginSpecialist to work on this with you.\"\n"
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

# --- HELPER METHODS ---
def parse_manager_json(text: str) -> Dict[str, Any]:
    try:
        clean_text = text.replace("```json", "").replace("```", "").strip()
        return json.loads(clean_text)
    except Exception:
        return {
            "is_project_initiation": False,
            "response": text
        }

def slugify(text: str) -> str:
    text = text.lower().strip()
    text = re.sub(r'[^\w\s-]', '', text)
    text = re.sub(r'[\s_-]+', '_', text)
    return text.strip('_')

def save_current_session():
    if not state.project_name and not state.project_goal:
        return
    
    if not state.current_session_id:
        proj_slug = slugify(state.project_name or "untitled")
        state.current_session_id = f"{proj_slug}_{int(time.time())}"
        
    sessions_dir = os.path.join(current_dir, "sessions")
    os.makedirs(sessions_dir, exist_ok=True)
    
    session_file = os.path.join(sessions_dir, f"{state.current_session_id}.json")
    try:
        with open(session_file, "w", encoding="utf-8") as f:
            json.dump(state.serialize_session(), f, indent=4)
        logger.info(f"Session saved successfully: {state.current_session_id}")
    except Exception as e:
        logger.error(f"Failed to save session: {e}")

def load_session_by_id(session_id: str) -> bool:
    sessions_dir = os.path.join(current_dir, "sessions")
    session_file = os.path.join(sessions_dir, f"{session_id}.json")
    if not os.path.exists(session_file):
        return False
        
    try:
        with open(session_file, "r", encoding="utf-8") as f:
            data = json.load(f)
            
        state.current_session_id = data.get("session_id", session_id)
        state.project_name = data.get("project_name", "")
        state.project_goal = data.get("project_goal", "")
        state.chat_state = data.get("chat_state", "manager")
        state.current_step_index = data.get("current_step_index", 0)
        state.active_specialist_role = data.get("active_specialist_role", "")
        state.roadmap = data.get("roadmap", [])
        state.chat_history = data.get("chat_history", [])
        
        # Reconstruct chat models
        manager_hist = data.get("manager_chat_history", [])
        specialist_hist = data.get("specialist_chat_history", [])
        
        # 1. Reconstruct Manager Chat
        if manager_hist:
            state.manager_chat = state.client.create_chat(
                system_instruction=MANAGER_SYSTEM_INSTRUCTION,
                domain="planning",
                history=manager_hist
            )
        else:
            state.manager_chat = None
            
        # 2. Reconstruct Specialist Chat
        if specialist_hist and state.chat_state == "specialist" and state.roadmap:
            step = state.roadmap[state.current_step_index]
            
            # Map role to domain key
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
                
            spec_instruction = make_specialist_instruction(
                role=step["role"],
                title=step["title"],
                description=step["description"],
                project_name=state.project_name
            )
            state.active_specialist_chat = state.client.create_chat(
                system_instruction=spec_instruction,
                domain=spec_domain,
                history=specialist_hist
            )
        else:
            state.active_specialist_chat = None
            
        logger.info(f"Session loaded successfully: {session_id}")
        return True
    except Exception as e:
        logger.error(f"Failed to load session {session_id}: {e}")
        return False

# --- API ENDPOINTS ---

@app.get("/api/status")
def get_status():
    """Returns the current project status, chatbot states, and active models."""
    # Attempt to load autonomous state if available
    state.master_agent.load_state()
    
    # Merge roadmap states
    current_roadmap = state.roadmap
    if state.master_agent.state.get("roadmap"):
        # If there is a saved autonomous project, expose it
        current_roadmap = state.master_agent.state["roadmap"]
        
    return {
        "session_id": state.current_session_id,
        "project_name": state.project_name or state.master_agent.state.get("project_name", ""),
        "project_goal": state.project_goal or state.master_agent.state.get("project_goal", ""),
        "architecture": state.master_agent.state.get("global_architecture_notes", "SQLite DB, modular design"),
        "roadmap": current_roadmap,
        "chat_state": state.chat_state,
        "current_step_index": state.current_step_index,
        "active_specialist_role": state.active_specialist_role,
        "provider": state.client.provider,
        "model": state.client.model,
        "history": state.chat_history
    }

@app.get("/api/config")
def get_config():
    """Exposes preferred models from config.py."""
    try:
        from wormhole_pm import config
        return {
            "default_gemini": getattr(config, "DEFAULT_GEMINI_MODEL", "gemini-2.5-flash"),
            "default_ollama": getattr(config, "DEFAULT_OLLAMA_MODEL", "llama3.2:latest"),
            "default_openai": getattr(config, "DEFAULT_OPENAI_MODEL", "gpt-4o-mini"),
            "gemini_api_key": getattr(config, "GEMINI_API_KEY", ""),
            "openai_api_key": getattr(config, "OPENAI_API_KEY", ""),
            "gemini_domain_models": getattr(config, "GEMINI_DOMAIN_MODELS", {}),
            "ollama_domain_models": getattr(config, "OLLAMA_DOMAIN_MODELS", {}),
            "openai_domain_models": getattr(config, "OPENAI_DOMAIN_MODELS", {})
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to read config: {str(e)}")

@app.post("/api/config")
def update_config(payload: Dict[str, Any] = Body(...)):
    """Dynamically rewrites preferred models in config.py."""
    config_path = os.path.join(current_dir, "wormhole_pm", "config.py")
    try:
        default_gemini = payload.get("default_gemini", "gemini-2.5-flash")
        default_ollama = payload.get("default_ollama", "llama3.2:latest")
        default_openai = payload.get("default_openai", "gpt-4o-mini")
        
        gemini_key = payload.get("gemini_api_key", "").strip()
        openai_key = payload.get("openai_api_key", "").strip()
        
        gemini_domain = payload.get("gemini_domain_models", {})
        ollama_domain = payload.get("ollama_domain_models", {})
        openai_domain = payload.get("openai_domain_models", {})
        
        config_content = f"""# wormhole_pm/config.py
# Dynamic configurations generated by Web Dashboard.

DEFAULT_GEMINI_MODEL = "{default_gemini}"
DEFAULT_OLLAMA_MODEL = "{default_ollama}"
DEFAULT_OPENAI_MODEL = "{default_openai}"

GEMINI_API_KEY = "{gemini_key}"
OPENAI_API_KEY = "{openai_key}"

GEMINI_DOMAIN_MODELS = {json.dumps(gemini_domain, indent=4)}

OLLAMA_DOMAIN_MODELS = {json.dumps(ollama_domain, indent=4)}

OPENAI_DOMAIN_MODELS = {json.dumps(openai_domain, indent=4)}
"""
        with open(config_path, "w", encoding="utf-8") as f:
            f.write(config_content)
            
        # Re-detect provider preferences in current Client
        if gemini_key:
            os.environ["GEMINI_API_KEY"] = gemini_key
        if openai_key:
            os.environ["OPENAI_API_KEY"] = openai_key
            
        state.client._detect_provider_and_model()
        return {"success": True, "message": "Configuration successfully updated!"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to save configurations: {str(e)}")

@app.get("/api/logs")
def get_execution_logs():
    """Returns the last 100 lines of execution logs."""
    if not os.path.exists(log_file_path):
        return {"logs": "[System Online. Standing by...]"}
        
    try:
        with open(log_file_path, "r", encoding="utf-8") as f:
            lines = f.readlines()
            last_lines = lines[-100:]
            return {"logs": "".join(last_lines)}
    except Exception as e:
        return {"logs": f"Error reading logs: {str(e)}"}

@app.get("/api/models")
def get_ollama_models():
    """Fetches currently downloaded Ollama models."""
    if state.client.ollama_installed:
        try:
            models_info = state.client.ollama.list()
            return {"success": True, "models": [m.get('model') or m.get('name') for m in models_info.get('models', [])]}
        except Exception as e:
            return {"success": False, "error": str(e), "models": []}
    return {"success": False, "error": "Ollama is not installed locally", "models": []}

@app.post("/api/init")
def initialize_project(payload: Dict[str, str] = Body(...)):
    """Starts a new planning session for the interactive chatbot."""
    goal = payload.get("goal", "").strip()
    if not goal:
        raise HTTPException(status_code=400, detail="Goal description cannot be empty.")
        
    state.project_goal = goal
    state.chat_history = []
    state.current_session_id = ""  # Reset active session ID on new init
    
    # Initialize manager chat
    state.manager_chat = state.client.create_chat(system_instruction=MANAGER_SYSTEM_INSTRUCTION, domain="planning")
    state.chat_state = "manager"
    
    # Query Manager to plan project
    logger.info(f"Initializing interactive project with goal: '{goal}'")
    raw_response = state.manager_chat.send_message(goal, json_mode=True)
    parsed = parse_manager_json(raw_response)
    
    state.chat_history.append({"role": "user", "name": "YOU", "content": goal})
    
    if parsed.get("is_project_initiation"):
        state.project_name = parsed.get("project_name", "New Project")
        state.roadmap = parsed.get("roadmap", [])
        state.current_step_index = 0
        
        state.chat_history.append({
            "role": "manager",
            "name": "Project Manager",
            "content": parsed.get("response"),
            "roadmap": state.roadmap
        })
        
        # Spawn first Specialist
        if state.roadmap:
            state.chat_state = "specialist"
            step = state.roadmap[state.current_step_index]
            state.active_specialist_role = step["role"]
            
            # Map role to domain key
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
                
            spec_instruction = make_specialist_instruction(
                role=step["role"],
                title=step["title"],
                description=step["description"],
                project_name=state.project_name
            )
            state.active_specialist_chat = state.client.create_chat(system_instruction=spec_instruction, domain=spec_domain)
            
            state.chat_history.append({
                "role": "system",
                "name": "SYSTEM",
                "content": f"Spun up {state.active_specialist_role} for Step 1: '{step['title']}'."
            })
    else:
        state.chat_history.append({
            "role": "manager",
            "name": "Project Manager",
            "content": parsed.get("response")
        })
        
    save_current_session()
    return get_status()

@app.post("/api/chat")
def handle_chat_message(payload: Dict[str, str] = Body(...)):
    """Receives chat messages and routes them dynamically based on states."""
    message = payload.get("message", "").strip()
    if not message:
        raise HTTPException(status_code=400, detail="Message cannot be empty.")
        
    state.chat_history.append({"role": "user", "name": "YOU", "content": message})
    
    # ----------------------------------------------------
    # STATE: MANAGER
    # ----------------------------------------------------
    if state.chat_state == "manager":
        if not state.manager_chat:
            state.manager_chat = state.client.create_chat(system_instruction=MANAGER_SYSTEM_INSTRUCTION, domain="planning")
            
        raw_response = state.manager_chat.send_message(message, json_mode=True)
        parsed = parse_manager_json(raw_response)
        
        if parsed.get("is_project_initiation"):
            state.project_name = parsed.get("project_name", "New Project")
            state.roadmap = parsed.get("roadmap", [])
            state.current_step_index = 0
            
            state.chat_history.append({
                "role": "manager",
                "name": "Project Manager",
                "content": parsed.get("response"),
                "roadmap": state.roadmap
            })
            
            if state.roadmap:
                state.chat_state = "specialist"
                step = state.roadmap[state.current_step_index]
                state.active_specialist_role = step["role"]
                
                # Map role to domain key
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
                    
                spec_instruction = make_specialist_instruction(
                    role=step["role"],
                    title=step["title"],
                    description=step["description"],
                    project_name=state.project_name
                )
                state.active_specialist_chat = state.client.create_chat(system_instruction=spec_instruction, domain=spec_domain)
                
                state.chat_history.append({
                    "role": "system",
                    "name": "SYSTEM",
                    "content": f"Spun up {state.active_specialist_role} for Step 1: '{step['title']}'."
                })
        else:
            state.chat_history.append({
                "role": "manager",
                "name": "Project Manager",
                "content": parsed.get("response")
            })

    # ----------------------------------------------------
    # STATE: SPECIALIST
    # ----------------------------------------------------
    elif state.chat_state == "specialist":
        step = state.roadmap[state.current_step_index]
        
        # Check for user forced completion
        if message.lower() in ["done", "next", "complete"]:
            specialist_response = "[REPORT: DONE] User has marked this step as complete."
            state.chat_history.append({
                "role": "system",
                "name": "SYSTEM",
                "content": "User requested milestone transition. Informing Manager..."
            })
        else:
            specialist_response = state.active_specialist_chat.send_message(message)
            state.chat_history.append({
                "role": "specialist",
                "name": state.active_specialist_role,
                "content": specialist_response
            })
            
        # Check for completion handshake
        if "[REPORT: DONE]" in specialist_response or "REPORT: DONE" in specialist_response:
            state.current_step_index += 1
            
            if state.current_step_index < len(state.roadmap):
                next_step = state.roadmap[state.current_step_index]
                state.active_specialist_role = next_step["role"]
                
                # Spawn next Specialist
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
                    
                spec_instruction = make_specialist_instruction(
                    role=next_step["role"],
                    title=next_step["title"],
                    description=next_step["description"],
                    project_name=state.project_name
                )
                state.active_specialist_chat = state.client.create_chat(system_instruction=spec_instruction, domain=spec_domain)
                
                # Notify Manager about transition
                transition_prompt = (
                    f"SYSTEM UPDATE: The specialist has successfully finalized the '{step['title']}' milestone!\n"
                    f"We are now moving to the next milestone: '{next_step['title']}' (Role: {next_step['role']}).\n"
                    f"Please summarize the accomplishment on '{step['title']}' and welcome the user to the next stage in your 'response' field. "
                    f"Keep is_project_initiation as false."
                )
                raw_response = state.manager_chat.send_message(transition_prompt, json_mode=True)
                parsed = parse_manager_json(raw_response)
                
                state.chat_history.append({
                    "role": "manager",
                    "name": "Project Manager",
                    "content": parsed.get("response")
                })
                
                state.chat_history.append({
                    "role": "system",
                    "name": "SYSTEM",
                    "content": f"Spun up {state.active_specialist_role} for Step {state.current_step_index + 1}: '{next_step['title']}'."
                })
            else:
                # Entire project finished! Reset to Manager State
                completion_prompt = (
                    f"SYSTEM UPDATE: All milestones for the '{state.project_name}' project have been successfully completed!\n"
                    f"Please write a celebratory final summary of the entire project's accomplishments in your 'response' field. "
                    f"Keep is_project_initiation as false."
                )
                raw_response = state.manager_chat.send_message(completion_prompt, json_mode=True)
                parsed = parse_manager_json(raw_response)
                
                state.chat_history.append({
                    "role": "manager",
                    "name": "Project Manager",
                    "content": f"🎉 **[PROJECT COMPLETED]**\n\n{parsed.get('response')}"
                })
                
                state.chat_state = "manager"
                state.roadmap = []
                state.current_step_index = 0
                state.active_specialist_chat = None
                state.active_specialist_role = ""

    save_current_session()
    return get_status()

# --- AUTONOMOUS ACTIONS ---

def run_autonomous_step_in_bg():
    """Runs a single pending step of the MasterAgent in the background."""
    try:
        res = state.master_agent.run_next_step()
        logger.info(f"Background verification completed: {res}")
    except Exception as e:
        logger.error(f"Background verification crashed: {e}")

@app.post("/api/run-step")
def trigger_autonomous_step(background_tasks: BackgroundTasks):
    """Triggers the MasterAgent verifier loop in the background."""
    state.master_agent.load_state()
    
    # Check if there is an initialized project
    if not state.master_agent.state.get("project_goal"):
        raise HTTPException(status_code=400, detail="No active project. Initialize one using the settings first.")
        
    pending = [s for s in state.master_agent.state["roadmap"] if s["status"] == "pending"]
    if not pending:
        return {"success": True, "message": "All milestones are already completed successfully!"}
        
    # Queue execution task
    background_tasks.add_task(run_autonomous_step_in_bg)
    return {"success": True, "message": f"Verification loop successfully triggered for: '{pending[0]['title']}'!"}

@app.post("/api/init-autonomous")
def initialize_autonomous_project(payload: Dict[str, str] = Body(...)):
    """Initializes a new autonomous project and plans the roadmap."""
    goal = payload.get("goal", "").strip()
    if not goal:
        raise HTTPException(status_code=400, detail="Goal description cannot be empty.")
        
    # Reset workspace and state
    state.master_agent.state = {
        "project_goal": "",
        "project_name": "",
        "global_architecture_notes": "",
        "roadmap": [],
        "completed_summaries": {},
        "global_context": ""
    }
    if os.path.exists(state.master_agent.state_file):
        os.remove(state.master_agent.state_file)
        
    # Generate roadmap
    res = state.master_agent.init_project(goal)
    if res.get("success") or state.master_agent.state.get("roadmap"):
        return {"success": True, "message": "Roadmap successfully generated!"}
    raise HTTPException(status_code=500, detail=res.get("error", "Roadmap generation failed."))

@app.post("/api/reset")
def reset_workspace():
    """Resets the interactive chatbot and autonomous project state."""
    # Reset chatbot variables
    state.manager_chat = None
    state.active_specialist_chat = None
    state.chat_state = "manager"
    state.project_name = ""
    state.project_goal = ""
    state.roadmap = []
    state.current_step_index = 0
    state.active_specialist_role = ""
    state.chat_history = []
    
    # Reset autonomous verifier state
    if os.path.exists(state.master_agent.state_file):
        try:
            os.remove(state.master_agent.state_file)
        except Exception:
            pass
            
    # Clean output_app folder
    workspace = get_workspace()
    for root, dirs, files in os.walk(workspace, topdown=False):
        for name in files:
            os.remove(os.path.join(root, name))
        for name in dirs:
            os.rmdir(os.path.join(root, name))
            
    logger.info("Workspace has been fully reset by Web UI.")
    return {"success": True, "message": "Workspace has been fully reset and cleared!"}

# --- SESSIONS HISTORY API ---

@app.get("/api/sessions")
def list_sessions():
    """Lists all saved project sessions."""
    sessions_dir = os.path.join(current_dir, "sessions")
    if not os.path.exists(sessions_dir):
        return {"sessions": []}
        
    sessions = []
    try:
        for filename in os.listdir(sessions_dir):
            if filename.endswith(".json"):
                file_path = os.path.join(sessions_dir, filename)
                with open(file_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    sessions.append({
                        "session_id": data.get("session_id"),
                        "project_name": data.get("project_name"),
                        "project_goal": data.get("project_goal"),
                        "chat_state": data.get("chat_state"),
                        "current_step_index": data.get("current_step_index"),
                        "roadmap_length": len(data.get("roadmap", [])),
                        "updated_at": data.get("updated_at", 0)
                    })
        # Sort sessions by updated_at descending
        sessions.sort(key=lambda s: s["updated_at"], reverse=True)
    except Exception as e:
        logger.error(f"Failed to list sessions: {e}")
        
    return {"sessions": sessions}

@app.post("/api/sessions/load")
def load_session_endpoint(payload: Dict[str, str] = Body(...)):
    """Loads a specific project session by ID."""
    session_id = payload.get("session_id", "").strip()
    if not session_id:
        raise HTTPException(status_code=400, detail="session_id is required.")
        
    success = load_session_by_id(session_id)
    if not success:
        raise HTTPException(status_code=404, detail="Session file not found or failed to load.")
        
    return get_status()

@app.delete("/api/sessions/{session_id}")
def delete_session(session_id: str):
    """Deletes a specific project session by ID."""
    sessions_dir = os.path.join(current_dir, "sessions")
    session_file = os.path.join(sessions_dir, f"{session_id}.json")
    if os.path.exists(session_file):
        try:
            os.remove(session_file)
            if state.current_session_id == session_id:
                state.current_session_id = ""
            return {"success": True, "message": "Session deleted successfully."}
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Failed to delete session: {e}")
    else:
        raise HTTPException(status_code=404, detail="Session not found.")

# Serve the static single-page web panel
@app.get("/", response_class=HTMLResponse)
def serve_index():
    static_file_path = os.path.join(current_dir, "static", "index.html")
    if os.path.exists(static_file_path):
        with open(static_file_path, "r", encoding="utf-8") as f:
            return f.read()
    return HTMLResponse("<h1>Wormhole PM Dashboard loading... static/index.html not found.</h1>", status_code=404)

# Create static asset routes
os.makedirs(os.path.join(current_dir, "static"), exist_ok=True)
app.mount("/static", StaticFiles(directory=os.path.join(current_dir, "static")), name="static")

if __name__ == "__main__":
    import uvicorn
    # Start web application on port 8000
    uvicorn.run(app, host="127.0.0.1", port=8000)
