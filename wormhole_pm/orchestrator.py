import os
import json
import logging
from typing import Dict, Any, List, Optional
from .llm_client import LLMClient
from .specialists import SpecialistAgent
from .verifier import run_self_correction_loop

logger = logging.getLogger("WormholePM.Orchestrator")

class MasterAgent:
    """
    The Orchestrator (Master Agent). 
    Maintains high-level project goals, global architectural state, 
    generates structured roadmaps, and delegates micro-tasks to Specialists.
    """
    def __init__(self, client: LLMClient, workspace_cwd: str):
        self.client = client
        self.workspace_cwd = workspace_cwd
        self.state_file = os.path.join(self.workspace_cwd, ".project_state.json")
        self.state: Dict[str, Any] = {
            "project_goal": "",
            "project_name": "",
            "global_architecture_notes": "",
            "roadmap": [],
            "completed_summaries": {},
            "global_context": ""
        }

    def load_state(self) -> bool:
        """Loads state from the .project_state.json file if it exists."""
        if os.path.exists(self.state_file):
            try:
                with open(self.state_file, "r", encoding="utf-8") as f:
                    self.state = json.load(f)
                logger.info(f"Loaded existing project state from '{self.state_file}'.")
                return True
            except Exception as e:
                logger.error(f"Failed to load project state: {e}")
        return False

    def save_state(self):
        """Saves current state to the .project_state.json file."""
        try:
            os.makedirs(self.workspace_cwd, exist_ok=True)
            with open(self.state_file, "w", encoding="utf-8") as f:
                json.dump(self.state, f, indent=2)
            logger.debug(f"Saved project state to '{self.state_file}'.")
        except Exception as e:
            logger.error(f"Failed to save project state: {e}")

    def init_project(self, goal: str) -> Dict[str, Any]:
        """
        Initializes a new project by generating a high-level roadmap of decoupled milestones.
        """
        logger.info(f"Initializing project with goal: '{goal}'")
        self.state["project_goal"] = goal
        
        system_instruction = (
            "You are a Principal Software Architect and Technical Project Manager.\n"
            "Your job is to read the user's high-level goal and break it down into a logical, step-by-step roadmap.\n"
            "CRITICAL RULES:\n"
            "1. Each milestone step must focus on exactly ONE file (e.g. database module, API backend, CLI runner, test file).\n"
            "2. Keep the roadmap short and clean (typically 3 to 6 steps).\n"
            "3. Decouple dependencies (e.g. database schema setup first, then backend logic, then frontend/CLI UI, then tests).\n"
            "4. Provide a valid 'validation_command' for every step that runs the script and exits 0 on success (e.g., 'python3 db.py' or 'python3 -m unittest test_api.py').\n"
            "5. Output ONLY a valid raw JSON object. Do not wrap in markdown or add explanations. Perfect JSON structure is mandatory."
        )
        
        prompt = (
            f"Generate a project roadmap to build the following app:\n"
            f"'{goal}'\n\n"
            f"Format your response EXACTLY as this JSON template:\n"
            f"{{\n"
            f"  \"project_name\": \"Name of the app\",\n"
            f"  \"global_architecture_notes\": \"Summary of architectural design decisions, e.g. SQLite, MVC, etc.\",\n"
            f"  \"roadmap\": [\n"
            f"    {{\n"
            f"      \"id\": 1,\n"
            f"      \"title\": \"Create Database Layer\",\n"
            f"      \"description\": \"Implement the database schemas and CRUD wrappers in a db module\",\n"
            f"      \"file_path\": \"db.py\",\n"
            f"      \"specialist_role\": \"DatabaseArchitect\",\n"
            f"      \"validation_command\": \"python3 db.py\"\n"
            f"    }}\n"
            f"  ]\n"
            f"}}"
        )
        
        response_text = self.client.generate_content(prompt, system_instruction=system_instruction, json_mode=True, domain="planning")
        
        # Clean response text in case LLMs wrapped it in markdown code blocks
        clean_text = response_text.replace("```json", "").replace("```", "").strip()
        
        try:
            roadmap_data = json.loads(clean_text)
            self.state["project_name"] = roadmap_data.get("project_name", "App Project")
            self.state["global_architecture_notes"] = roadmap_data.get("global_architecture_notes", "")
            
            # Map steps to pending state
            roadmap = []
            for step in roadmap_data.get("roadmap", []):
                step["status"] = "pending"
                step["summary"] = ""
                roadmap.append(step)
                
            self.state["roadmap"] = roadmap
            self.state["completed_summaries"] = {}
            self.state["global_context"] = f"Architecture: {self.state['global_architecture_notes']}"
            
            self.save_state()
            logger.info(f"Project '{self.state['project_name']}' successfully initialized with {len(roadmap)} steps.")
            return {"success": True, "project_name": self.state["project_name"], "steps_count": len(roadmap)}
            
        except Exception as e:
            logger.error(f"Failed to parse generated roadmap JSON: {e}. Raw output: {response_text}")
            # Safe basic fallback
            self.state["project_name"] = "Fallback Project"
            self.state["global_architecture_notes"] = "SQLite database and single file Python application"
            self.state["roadmap"] = [
                {
                    "id": 1,
                    "title": "Create SQLite Database and App Logic",
                    "description": f"Write the entire application according to user goal: {goal}",
                    "file_path": "app.py",
                    "specialist_role": "BackendDeveloper",
                    "validation_command": "python3 app.py",
                    "status": "pending",
                    "summary": ""
                }
            ]
            self.save_state()
            return {"success": False, "error": f"JSON parsing failed, initialized fallback: {e}"}

    def consolidate_context(self) -> str:
        """
        Consolidates the high-level architectural state of the project.
        Creates a clean global context for specialists, avoiding token bloat and context drift.
        """
        context_parts = [
            f"=== GLOBAL PROJECT CONTEXT ===",
            f"Project Name: {self.state['project_name']}",
            f"Overall Goal: {self.state['project_goal']}",
            f"Architecture Notes: {self.state['global_architecture_notes']}",
            f"\n=== COMPLETED COMPONENTS SO FAR ==="
        ]
        
        has_completed = False
        for path, summary in self.state["completed_summaries"].items():
            context_parts.append(f"- File: '{path}' -> {summary}")
            has_completed = True
            
        if not has_completed:
            context_parts.append("(No components completed yet. We are starting fresh.)")
            
        # Compile lists of files in directory
        context_parts.append(f"\n=== WORKSPACE FILES ===")
        files_in_ws = []
        for root, _, files in os.walk(self.workspace_cwd):
            # Skip hidden files and venv
            if ".project_state.json" in files:
                files.remove(".project_state.json")
            if "venv" in root or ".git" in root or "__pycache__" in root:
                continue
            for f in files:
                rel_path = os.path.relpath(os.path.join(root, f), self.workspace_cwd)
                files_in_ws.append(rel_path)
                
        if files_in_ws:
            context_parts.append(", ".join([f"'{f}'" for f in files_in_ws]))
        else:
            context_parts.append("None")
            
        context_parts.append("================================")
        return "\n".join(context_parts)

    def run_next_step(self) -> Dict[str, Any]:
        """
        Finds the next pending step, spins up its Specialist Agent, 
        and runs the self-correction verification loop.
        """
        self.load_state()
        
        # 1. Find next pending step
        next_step = None
        for step in self.state["roadmap"]:
            if step["status"] == "pending":
                next_step = step
                break
                
        if not next_step:
            logger.info("All steps are already completed!")
            return {"status": "all_completed"}
            
        step_id = next_step["id"]
        role = next_step["specialist_role"]
        file_path = next_step["file_path"]
        title = next_step["title"]
        desc = next_step["description"]
        val_cmd = next_step["validation_command"]
        
        logger.info(f"--- Running Milestone {step_id}: {title} (Role: {role}) ---")
        next_step["status"] = "in_progress"
        self.save_state()
        
        # 2. Consolidate Context
        global_context_str = self.consolidate_context()
        
        # 3. Spawn Specialist Agent
        specialist = SpecialistAgent(role=role, client=self.client)
        
        # 4. Formulate task instructions
        instruction = (
            f"YOUR TASK:\n"
            f"Milestone Title: {title}\n"
            f"Task Description: {desc}\n"
            f"Target File to write/modify: '{file_path}'\n\n"
            f"{global_context_str}\n\n"
            f"INSTRUCTIONS:\n"
            f"1. Implement the requested module cleanly.\n"
            f"2. Output the complete source code inside a single standard markdown code block.\n"
            f"3. Make sure the code runs and conforms to the project architecture.\n"
            f"4. Do not include placeholders, empty comments, or leave tasks 'for the reader to implement'."
        )
        
        # 5. Run the Specialist
        try:
            worker_result = specialist.run_task(
                task_instruction=instruction, 
                target_file=file_path, 
                workspace_cwd=self.workspace_cwd
            )
        except Exception as e:
            logger.error(f"Specialist execution failed: {e}")
            next_step["status"] = "pending"
            self.save_state()
            return {"status": "failed", "error": f"Specialist crashed: {e}"}
            
        # 6. Run automated verification & self-correction loop
        logger.info(f"Triggering auto-verification loop: '{val_cmd}'...")
        verification_report = run_self_correction_loop(
            specialist_agent=specialist,
            task_description=desc,
            file_path=file_path,
            command=val_cmd,
            cwd=self.workspace_cwd,
            max_retries=3
        )
        
        if verification_report["success"]:
            # Successfully completed!
            next_step["status"] = "completed"
            next_step["summary"] = worker_result["summary"]
            
            # Store summary in global context state
            self.state["completed_summaries"][file_path] = worker_result["summary"]
            self.save_state()
            
            logger.info(f"--- Successfully Finished Milestone {step_id}! ---\n")
            return {
                "status": "success",
                "step_id": step_id,
                "title": title,
                "file_path": file_path,
                "summary": worker_result["summary"]
            }
        else:
            # Failed to verify after retries
            next_step["status"] = "pending"  # Reset to pending for retry
            self.save_state()
            logger.error(f"--- Milestone {step_id} failed verification: {verification_report['last_error']} ---\n")
            return {
                "status": "failed",
                "step_id": step_id,
                "title": title,
                "error": verification_report["last_error"]
            }
