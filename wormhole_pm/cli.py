import os
import argparse
import logging
from .llm_client import LLMClient
from .orchestrator import MasterAgent
from .utils import (
    GREEN, BLUE, YELLOW, RED, CYAN, BOLD, RESET,
    get_workspace, print_banner
)

# Silence standard logging of client wrappers to keep CLI ultra clean
logging.getLogger("WormholePM.LLMClient").setLevel(logging.WARNING)
logging.getLogger("WormholePM.Specialists").setLevel(logging.WARNING)
logging.getLogger("WormholePM.Verifier").setLevel(logging.WARNING)
logging.getLogger("WormholePM.Orchestrator").setLevel(logging.INFO)

# Setup root CLI logging
logging.basicConfig(level=logging.WARNING, format="%(message)s")

def check_status(agent: MasterAgent):
    """Prints the current project details and roadmap milestones."""
    if not agent.load_state():
        print(f"\n{YELLOW}⚠️ No active project found. Initialize one using:{RESET}")
        print(f"  {BOLD}python3 wormhole_pm.py init \"Your app description\" {RESET}\n")
        return False
        
    print(f"\n{CYAN}{BOLD}=== PROJECT STATUS ==={RESET}")
    print(f"{BOLD}Project Name:{RESET} {agent.state['project_name']}")
    print(f"{BOLD}Active Model:{RESET} {agent.client.provider.upper()} ({agent.client.model})")
    print(f"{BOLD}Overall Goal:{RESET} {agent.state['project_goal']}")
    print(f"{BOLD}Workspace:   {RESET} {agent.workspace_cwd}")
    print(f"{BOLD}Architecture:{RESET} {agent.state['global_architecture_notes']}")
    
    print(f"\n{CYAN}{BOLD}=== ROADMAP MILESTONES ==={RESET}")
    for step in agent.state["roadmap"]:
        status = step["status"]
        if status == "completed":
            status_marker = f"{GREEN}✔ [COMPLETED]{RESET}"
        elif status == "in_progress":
            status_marker = f"{YELLOW}⏳ [IN PROGRESS]{RESET}"
        else:
            status_marker = f"{BLUE}☐ [PENDING]{RESET}"
            
        print(f"\n{BOLD}Step {step['id']}: {step['title']}{RESET}  ({status_marker})")
        print(f"  {BOLD}Target File:{RESET} {step['file_path']}")
        print(f"  {BOLD}Specialist: {RESET} {step['specialist_role']}")
        print(f"  {BOLD}Verification Command:{RESET} `{step['validation_command']}`")
        print(f"  {BOLD}Description:{RESET} {step['description']}")
        if step["summary"]:
            print(f"  {BOLD}Summary:{RESET} {step['summary']}")
            
    print("-" * 50)
    return True

def run_step(agent: MasterAgent) -> bool:
    """Runs a single pending milestone step."""
    if not agent.load_state():
        print(f"{RED}Error: Project not initialized.{RESET}")
        return False
        
    next_step = None
    for step in agent.state["roadmap"]:
        if step["status"] == "pending":
            next_step = step
            break
            
    if not next_step:
        print(f"\n{GREEN}🎉 All milestones are already completed! Nothing to run.{RESET}\n")
        return True
        
    print(f"\n{YELLOW}🚀 Starting Milestone {next_step['id']}: {next_step['title']}{RESET}")
    print(f"Spawning Specialist: {BOLD}{next_step['specialist_role']}{RESET} to create '{next_step['file_path']}'...")
    
    # Run Orchestrator
    result = agent.run_next_step()
    
    if result["status"] == "success":
        print(f"\n{GREEN}✅ Step {result['step_id']} completed successfully!{RESET}")
        print(f"{BOLD}Specialist Summary:{RESET} {result['summary']}")
        print(f"Written file to: {BOLD}output_app/{result['file_path']}{RESET}\n")
        return True
    else:
        print(f"\n{RED}❌ Step execution failed: {result.get('error', 'Unknown Error')}{RESET}\n")
        return False

def run_all_steps(agent: MasterAgent):
    """Executes all pending roadmap steps sequentially."""
    if not agent.load_state():
        print(f"{RED}Error: Project not initialized.{RESET}")
        return
        
    print(f"\n{CYAN}{BOLD}=== STARTING AUTOMATED RUN-ALL LOOP ==={RESET}")
    
    while True:
        # Find if there are pending steps
        pending_exists = any(s["status"] == "pending" for s in agent.state["roadmap"])
        if not pending_exists:
            print(f"\n{GREEN}🎉 All milestones have been completed successfully!{RESET}\n")
            break
            
        success = run_step(agent)
        if not success:
            print(f"{RED}🛑 Automation stopped due to validation failure.{RESET}\n")
            break

def main():
    print_banner()
    
    parser = argparse.ArgumentParser(description="Wormhole PM - Hierarchical Multi-Agent Context Manager")
    subparsers = parser.add_subparsers(dest="command", help="Available commands")
    
    # init
    init_parser = subparsers.add_parser("init", help="Initialize a new app build project")
    init_parser.add_argument("goal", type=str, help="High-level description of what you want to build")
    
    # status
    subparsers.add_parser("status", help="Show the current project configuration and roadmap")
    
    # run
    subparsers.add_parser("run", help="Execute the next pending roadmap step")
    
    # run-all
    subparsers.add_parser("run-all", help="Automatically execute all pending roadmap steps sequentially")
    
    # reset
    subparsers.add_parser("reset", help="Reset the project state and delete output folder contents")
    
    args = parser.parse_args()
    
    # Initialize client and orchestrator
    client = LLMClient()
    workspace = get_workspace()
    agent = MasterAgent(client, workspace)
    
    if args.command == "init":
        print(f"{CYAN}Generating project roadmap for: \"{args.goal}\"...{RESET}")
        res = agent.init_project(args.goal)
        if res["success"]:
            print(f"\n{GREEN}✔ Success! Created project roadmap.{RESET}")
            check_status(agent)
        else:
            print(f"\n{YELLOW}⚠️ Roadmap created with a fallback schema: {res.get('error')}{RESET}")
            check_status(agent)
            
    elif args.command == "status":
        check_status(agent)
        
    elif args.command == "run":
        run_step(agent)
        
    elif args.command == "run-all":
        run_all_steps(agent)
        
    elif args.command == "reset":
        confirm = input(f"{RED}{BOLD}Are you sure you want to reset and delete all files in output_app/? (y/N): {RESET}").strip().lower()
        if confirm == 'y':
            # Delete project state json
            if os.path.exists(agent.state_file):
                os.remove(agent.state_file)
            # Delete contents in output_app
            for root, dirs, files in os.walk(workspace, topdown=False):
                for name in files:
                    os.remove(os.path.join(root, name))
                for name in dirs:
                    os.rmdir(os.path.join(root, name))
            print(f"\n{GREEN}✔ Workspace has been fully reset.{RESET}\n")
        else:
            print("\nReset canceled.\n")
            
    else:
        parser.print_help()
