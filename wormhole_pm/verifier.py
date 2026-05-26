import subprocess
import os
import logging
from typing import Dict, Any, Optional

logger = logging.getLogger("WormholePM.Verifier")

def execute_validation(command: str, cwd: str, timeout: int = 30) -> Dict[str, Any]:
    """
    Executes a shell command in a specified directory, capturing outputs and exit code.
    """
    logger.info(f"Running validation command: '{command}' in '{cwd}'...")
    try:
        # Run command synchronously with a timeout
        result = subprocess.run(
            command,
            shell=True,
            cwd=cwd,
            text=True,
            capture_output=True,
            timeout=timeout
        )
        return {
            "success": result.returncode == 0,
            "exit_code": result.returncode,
            "stdout": result.stdout,
            "stderr": result.stderr,
            "error": None
        }
    except subprocess.TimeoutExpired as e:
        logger.warning(f"Command execution timed out after {timeout} seconds.")
        return {
            "success": False,
            "exit_code": -1,
            "stdout": e.stdout or "",
            "stderr": e.stderr or f"Execution timed out after {timeout}s.",
            "error": "TimeoutExpired"
        }
    except Exception as e:
        logger.error(f"Error executing command '{command}': {e}")
        return {
            "success": False,
            "exit_code": -1,
            "stdout": "",
            "stderr": str(e),
            "error": type(e).__name__
        }

def run_self_correction_loop(
    specialist_agent,
    task_description: str,
    file_path: str,
    command: str,
    cwd: str,
    max_retries: int = 3
) -> Dict[str, Any]:
    """
    Runs the validation command. If it fails, prompts the specialist agent 
    with the error to self-correct the code, and re-runs up to max_retries.
    """
    attempt = 1
    
    # Resolve absolute path for logging
    abs_file_path = os.path.join(cwd, file_path) if not os.path.isabs(file_path) else file_path
    
    while attempt <= max_retries:
        logger.info(f"[VERIFIER] Attempt {attempt}/{max_retries} to validate code...")
        
        # 1. Run the validation
        report = execute_validation(command, cwd=cwd)
        
        if report["success"]:
            logger.info(f"[VERIFIER] ✅ Validation passed on attempt {attempt}!")
            return {
                "success": True,
                "attempts": attempt,
                "stdout": report["stdout"],
                "stderr": report["stderr"],
                "last_error": None
            }
        
        # 2. Validation failed. Log the details
        logger.warning(f"[VERIFIER] ❌ Validation failed on attempt {attempt}!")
        logger.warning(f"[VERIFIER] Exit Code: {report['exit_code']}")
        logger.warning(f"[VERIFIER] Stderr: {report['stderr'][:300]}")
        
        if attempt == max_retries:
            logger.error("[VERIFIER] Max retries reached. Failing validation.")
            break
            
        # 3. Prompt the Specialist to self-correct
        logger.info(f"[VERIFIER] Instructing Specialist ({specialist_agent.role}) to self-correct...")
        
        # Read the current contents of the failing file to supply back to the Specialist
        current_content = ""
        if os.path.exists(abs_file_path):
            with open(abs_file_path, "r", encoding="utf-8") as f:
                current_content = f.read()
                
        correction_prompt = (
            f"The validation command failed. We need to fix the bugs in '{file_path}'.\n\n"
            f"--- VALIDATION COMMAND ---\n"
            f"{command}\n\n"
            f"--- EXIT CODE ---\n"
            f"{report['exit_code']}\n\n"
            f"--- SYSTEM ERROR / STDERR ---\n"
            f"{report['stderr']}\n\n"
            f"--- SYSTEM OUTPUT / STDOUT ---\n"
            f"{report['stdout']}\n\n"
            f"--- CURRENT CONTENT OF '{file_path}' ---\n"
            f"```python\n{current_content}\n```\n\n"
            f"Please review the error. Output the FULL corrected file content. "
            f"Make sure to resolve the error and handle any potential edge cases."
        )
        
        # Ask specialist to correct it
        try:
            specialist_agent.correct_code(correction_prompt, abs_file_path)
        except Exception as e:
            logger.error(f"[VERIFIER] Failed to call Specialist for self-correction: {e}")
            return {
                "success": False,
                "attempts": attempt,
                "stdout": report["stdout"],
                "stderr": report["stderr"],
                "last_error": f"Agent correction failed: {str(e)}"
            }
            
        attempt += 1
        
    return {
        "success": False,
        "attempts": attempt,
        "stdout": report["stdout"],
        "stderr": report["stderr"],
        "last_error": report["stderr"] or "Command failed"
    }
