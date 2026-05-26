import os

# Setup ANSI colors
GREEN = "\033[92m"
BLUE = "\033[94m"
YELLOW = "\033[93m"
RED = "\033[91m"
CYAN = "\033[96m"
BOLD = "\033[1m"
RESET = "\033[0m"

def get_workspace() -> str:
    """Returns the workspace path inside Context/output_app/."""
    current_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    workspace = os.path.join(current_dir, "output_app")
    os.makedirs(workspace, exist_ok=True)
    return workspace

def print_banner():
    print(f"""{CYAN}{BOLD}
██╗    ██╗ ██████╗ ██████╗ ███╗   ███╗██╗  ██╗ ██████╗ ██╗     ███████╗    ██████╗ ███╗   ███╗
██║    ██║██╔═══██╗██╔══██╗████╗ ████║██║  ██║██╔═══██╗██║     ██╔════╝    ██╔══██╗████╗ ████║
██║ █╗ ██║██║   ██║██████╔╝██╔████╔██║███████║██║   ██║██║     █████╗      ██████╔╝██╔████╔██║
██║███╗██║██║   ██║██╔══██╗██║╚██╔╝██║██╔══██║██║   ██║██║     ██╔══╝      ██╔═══╝ ██║╚██╔╝██║
╚███╔███╔╝╚██████╔╝██║  ██║██║ ╚═╝ ██║██║  ██║╚██████╔╝███████╗███████╗    ██║     ██║ ╚═╝ ██║
 ╚══╝╚══╝  ╚═════╝ ╚═╝  ╚═╝╚═╝     ╚═╝╚═╝  ╚═╝ ╚═════╝ ╚══════╝╚══════╝    ╚═╝     ╚═╝     ╚═╝
                               {YELLOW}Master-Slave Context Management System{RESET}
    """)
