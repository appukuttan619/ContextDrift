import os
import re
import logging
from typing import Dict, Any, Optional
from .llm_client import LLMClient

logger = logging.getLogger("WormholePM.Specialists")

ROLE_SYSTEM_PROMPTS = {
    "DatabaseArchitect": """You are an expert Database Architect Specialist.
Your job is to design robust, clean database schemas and helper modules.
You prioritize:
1. Correct schema definitions, constraints (foreign keys, check constraints, default values).
2. Clean database connection lifecycle management (opening, closing, connection pools).
3. Highly optimized queries with proper indexing.
4. Clean Python interfaces/wrappers for executing CRUD operations.

You must output the complete source code inside a single standard markdown code block. Do not explain, do not add conversational text, output ONLY the code block.""",

    "BackendDeveloper": """You are an expert Backend Developer Specialist.
Your job is to write server-side code, business logic, endpoints, or utility modules in Python.
You prioritize:
1. Complete, functional code with extensive error-handling and logging.
2. Code readability and clean structure.
3. Modular functions that are easy to test and import.
4. Integration with existing modules (like database layers).

You must output the complete source code inside a single standard markdown code block. Do not explain, do not add conversational text, output ONLY the code block.""",

    "FrontendDeveloper": """You are an expert Frontend Developer Specialist.
Your job is to create beautiful, interactive, and responsive web pages or CLI interfaces.
You prioritize:
1. Outstanding layout, intuitive UX, and clean visual structure.
2. Complete JavaScript DOM logic for dynamic interactions (login forms, dashboard tables).
3. Vanilla CSS styling, avoiding placeholders or empty templates.
4. Smooth transitions and clear success/error state indicators for all operations.

You must output the complete source code inside a single standard markdown code block. Do not explain, do not add conversational text, output ONLY the code block.""",

    "QAEngineer": """You are an expert Quality Assurance (QA) and Testing Specialist.
Your job is to write comprehensive unit and integration tests (using python's `unittest` or simple assert scripts) to verify code correctness.
You prioritize:
1. Testing all main logic flows and edge cases (successes, validation failures, exceptions).
2. Clean setup/teardown methods (e.g. mocking databases or using in-memory databases).
3. Executable test scripts that can be run from the shell (e.g. `python3 test_file.py`).
4. Writing tests that provide highly descriptive output on failure.

You must output the complete source code inside a single standard markdown code block. Do not explain, do not add conversational text, output ONLY the code block."""
}

class SpecialistAgent:
    """
    Specialist worker agent (Slave) that operates in a clean, state-free environment
    to execute a targeted micro-task.
    """
    def __init__(self, role: str, client: LLMClient):
        self.role = role
        self.client = client
        self.system_instruction = ROLE_SYSTEM_PROMPTS.get(
            role, 
            "You are a Senior Software Developer. Write high-quality, bug-free, fully functional code inside a single markdown code block."
        )
        
        # Map role to domain for dynamic routing
        normalized_role = role.lower().replace(" ", "").replace("_", "").replace("-", "")
        domain = "default"
        if any(kw in normalized_role for kw in ["login", "auth", "security", "crypt"]):
            domain = "security"
        elif any(kw in normalized_role for kw in ["db", "database", "sql", "schema", "back", "server", "api", "logic", "front", "web", "ui", "ux", "client", "code", "dev"]):
            domain = "coding"
        elif any(kw in normalized_role for kw in ["test", "qa", "assert", "verify"]):
            domain = "testing"
        elif any(kw in normalized_role for kw in ["plan", "manager", "pm", "architect"]):
            domain = "planning"
            
        # Initialize a fresh state-free chat session (The "Wormhole")
        self.chat = self.client.create_chat(system_instruction=self.system_instruction, domain=domain)

    def _extract_code_block(self, text: str) -> str:
        """
        Robustly extracts code contents from a markdown code block.
        Supports standard triple-backtick formats with/without language tags.
        """
        pattern = r"```(?:\w+)?\n(.*?)\n```"
        match = re.search(pattern, text, re.DOTALL)
        if match:
            return match.group(1)
        
        # Try a more relaxed pattern if triple-backticks didn't match perfectly
        if "```" in text:
            parts = text.split("```")
            if len(parts) >= 3:
                # The content between the first set of triple backticks
                content = parts[1]
                # Strip the language prefix if present (e.g. 'python\n')
                first_line = content.split('\n')[0]
                if re.match(r'^[a-zA-Z0-9#\-\+_]+$', first_line.strip()):
                    return '\n'.join(content.split('\n')[1:])
                return content
                
        # Return entire text as a fallback if no code block tags were parsed
        return text.strip()

    def run_task(self, task_instruction: str, target_file: str, workspace_cwd: str) -> Dict[str, Any]:
        """
        Executes a coding task: generates code, writes it to target_file, and returns summary.
        """
        logger.info(f"Specialist ({self.role}) starting task on file: '{target_file}'...")
        
        # Send task instruction to the worker
        response_text = self.chat.send_message(task_instruction)
        
        # Extract code and write to file
        code_content = self._extract_code_block(response_text)
        
        abs_target_path = os.path.join(workspace_cwd, target_file)
        os.makedirs(os.path.dirname(abs_target_path), exist_ok=True)
        
        with open(abs_target_path, "w", encoding="utf-8") as f:
            f.write(code_content)
            
        logger.info(f"Specialist successfully wrote {len(code_content)} characters to '{target_file}'.")
        
        # Ask worker to synthesize a brief report of what they accomplished
        report_prompt = (
            "Briefly list the features you just implemented in that code. "
            "Write in a single, short paragraph of 2-3 sentences. No conversational filler."
        )
        summary = self.chat.send_message(report_prompt)
        
        return {
            "success": True,
            "file_written": target_file,
            "summary": summary,
            "code_written": code_content
        }

    def correct_code(self, error_prompt: str, target_file: str) -> str:
        """
        Triggered by the verifier loop. Takes execution failure details, 
        regenerates corrected code, and overwrites the file.
        """
        logger.info(f"Specialist ({self.role}) is self-correcting '{target_file}'...")
        
        # Send error details to the worker
        response_text = self.chat.send_message(error_prompt)
        
        # Extract and overwrite
        corrected_code = self._extract_code_block(response_text)
        
        # If the file path is relative to workspace, the caller handles Cwd or we assume it's absolute
        with open(target_file, "w", encoding="utf-8") as f:
            f.write(corrected_code)
            
        logger.info(f"Specialist overwrote '{target_file}' with corrected code.")
        return corrected_code
