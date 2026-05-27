# AI Assistant Instructions, History & Objectives Log

This file is a persistent memory and handoff log for AI coding assistants (such as Antigravity) working on the `Context` project. 

> [!IMPORTANT]
> **HANDOVER INSTRUCTION FOR THE NEXT AI ASSISTANT:**
> 1. **Always read this file first** on startup to understand the current architecture, history of changes, and objectives.
> 2. **Always update this file** at the end of your session or whenever you make changes to the code, documenting what you did and outlining the next objectives.

---

## 1. Project Overview & Objective

The `Context` project is **Wormhole PM**—a highly intelligent, Master-Slave (stateful-stateless) context management system designed to completely prevent **context drift** and token bloat when running LLMs like Google Gemini.

### The Core Anti-Context-Drift Architecture:
1. **Stateful Master Agent (Manager)**: Keeps a long-running, continuous chat session to track high-level software blueprints, roadmap milestones, and direct communication. It never sees the messy code drafts or correction logs, keeping its context window completely clean.
2. **Stateless Slave Agents (Specialists)**: Spun up on the fly in fresh, state-free chat sessions (the "Wormhole") to solve single, targeted micro-tasks (like designing a user authentication table or dashboard views). They draft and self-correct, and once the task is finished, their session is immediately destroyed.

---

## 2. History of Recent Code Modifications

We have made major improvements and bug fixes across the repository:

### Phase 1: Context & Fallback Setup
- **`main.py` Restored**: Restored the original prototype designed to run the context management loop (which was temporarily overwritten by the target application's CLI logic).
- **`llm_client.py` Integration**: Refactored `main.py` to use your unified `LLMClient` instead of raw `google.genai.Client`. This automatically checks for `GEMINI_API_KEY` in the environment, fallback defaults, and provides a **100% offline fallback to local Ollama (`qwen2.5-coder`)** if the key is missing or invalid.
- **Model Resolution & Quota Fix**: Discovered that Google Gemini 2.0 Free Tier models were disabled (returning `limit: 0` / `Quota Exceeded` errors). Updated the default model in `llm_client.py` to **`gemini-2.5-flash`**, which has full active quota.
- **Robust Startup Quota Verification**: Replaced the default administrative model-listing key-test with a real, lightweight `generate_content` test call in `llm_client.py`'s `_detect_provider_and_model`. This correctly catches `429 Quota Exceeded` errors on boot if the user's daily API limits are exhausted, ensuring immediate, graceful fallback to local Ollama.

### Phase 2: Interactive Stateful Chatbot Transition
- **Manager JSON Roadmapper**: Refactored the Manager's system instructions in `main.py` using strict JSON schemas and few-shot examples to output structured roadmaps (steps, roles, and descriptions) when a project is initiated.
- **Direct Specialist Routing**: Transformed `main.py` into an interactive, multi-agent chatbot loop. When a project is initiated:
  1. The Manager plans the roadmap.
  2. The Manager spins up the first Specialist (e.g. `Security Architect`).
  3. The loop switches to `SPECIALIST` state and routes the user's inputs **directly to the active Specialist**.
  4. The prompt dynamically reflects the expert (e.g., `[Security Architect] YOU:`).
- **Milestone Handshake Transition**:
  - The Specialist is instructed to append `[REPORT: DONE]` to its message when requirements are fully gathered and code is designed.
  - Alternatively, the user can type `done` / `next` to trigger the transition.
  - The system catches this, reports progress to the Manager, and the Manager transitions to the next roadmap step, spawning the next Specialist and routing inputs to them seamlessly.
- **Critical SDK system_instruction Fix**: Fixed a critical bug in `llm_client.py`'s `send_message()` where the Google GenAI SDK would completely overwrite the chat session's initial `system_instruction` when a custom `GenerateContentConfig` was passed. System instructions are now explicitly re-applied on every message send.

### Phase 3: Project Restructuring and Modular Packaging
- **Modular Package Creation**: Restructured the flat codebase files into a highly clean, structured, and modular Python package named `wormhole_pm`.
- **Extracted Shared Utilities**: Consolidated ANSI color constants, system banners, and absolute workspace directory resolution logic (`get_workspace`) into `wormhole_pm/utils.py`.
- **Unit Test Consolidation**: Moved flat test files into the `tests/` directory as `tests/test_wormhole_pm.py` using package-relative imports, ensuring all unit tests pass cleanly.
- **Legacy Code Isolation**: Segregated all legacy prototypes (`first.py`, `test.py`, `ui.py`, `agent_manager.py`, `agent_manager1.py`, `check_models.py`, `llm_client.py`) into the `legacy/` directory to keep the root directory perfectly clean and professional.

### Phase 5: Dynamic Specialist Model Routing & Run-Time Fallbacks
- **Central Model Routing Preferences (`config.py`)**: Designed a centralized configuration file mapping specific task categories (`planning`, `coding`, `security`, `testing`) to lists of preferred models. Specially tuned for RTX 2050 (4GB VRAM) systems to prioritize ultra-lightweight models (like Llama 3.2 3B and Qwen 2.5 Coder 1.5B/3B).
- **Smart Model Resolution**: Built dynamic routing inside `llm_client.py`'s `get_model_for_domain(domain)` which queries local Ollama downloaded models or Gemini access on boot, and dynamically matches the agent session specifically to the best available expert.
- **Automatic Specialist Routing**: Connected domain mapping to spawning specialist states, interactive chats (`main.py`), and Master Agent roadmapping (`orchestrator.py`) to automatically route each specialist based on its role keywords.
- **Robust Mid-Execution Run-Time Fallbacks**: Upgraded `generate_content()` and `send_message()` in `llm_client.py` to catch raw Gemini API exceptions (rate limits, service drops, quota exhaustion) *mid-execution*, print a warning, automatically transition the session's state/history and the client's provider globally to `"ollama"`, and gracefully complete the operation without crashing or losing chat history.

### Phase 6: Persistent Project Sessions History & Dashboard Sync
- **Stateful History Reconstruction**: Upgraded `llm_client.py` and `UnifiedChatSession` to load saved messages into active stateful chatbot streams (supporting both Gemini chats and Ollama buffers).
- **Auto-Serialization Engine**: Configured automatic JSON saving under `/sessions/` on initialization and message updates.
- **REST endpoints & UI Registry**: Exposed list, load, and delete REST endpoints, and created a sleek, glassmorphic "Saved Project Sessions" panel inside the Control Center sidebar.

---

## 3. Current Active Codebase State

* **`main.py` (Root)**: The interactive multi-agent cooperative chat REPL that acts as the chatbot planner and simulator. It dynamically resolves domain keys from specialist roles to spawn chats on the best available expert model.
* **`wormhole_pm.py` (Root)**: The clean wrapper entry point routing CLI executions to `wormhole_pm.cli.main()`.
* **`wormhole_pm/` Package**:
  - **`__init__.py`**: Exports key system classes (`LLMClient`, `MasterAgent`, `SpecialistAgent`).
  - **`config.py`**: Holds centralized model routing preferences mapped by domain for Gemini and Ollama.
  - **`llm_client.py`**: Handles API key detection, Gemini/Ollama fallback, stateful sessions, dynamic model expert routing by domain, and metadata verification.
  - **`orchestrator.py`**: Manages stateful roadmapping, high-level project goals, and Specialist delegation.
  - **`specialists.py`**: Defines specialists' prompt definitions, instruction builders, role-to-domain keyword extraction, and the state-free `SpecialistAgent` wrapper.
  - **`verifier.py`**: Manages automated test executions and the iterative self-correction loops.
  - **`utils.py`**: Exposes central utility constants/methods (ANSI colors, directory paths, banner).
  - **`cli.py`**: Contains the command-line project orchestrator interface (supporting `init`, `status`, `run`, `run-all`, and `reset`).
* **`tests/`**: Contains `test_wormhole_pm.py` verifying package reliability and dynamic model routing logic.
* **`output_app/`**: Subfolder where the generated NoteKeeper target application (`db.py`, `cli.py`, `backend.py`, `main.py`, `ui.py`) is written and tested.
* **`legacy/`**: Houses older prototypes and flat root modules to preserve references without cluttering current workspace.

---

## 4. Open Objectives & Next Steps (For Future AI Assistants)

1. **Expanding Specialists**: Add specialized system instructions for more roles (e.g. QA Engineers, Frontend/Backend Developers, DevOps) inside `wormhole_pm/specialists.py`.
2. **File Writing Integration**: Further integrate code generation inside the interactive Specialist chat loop so that modules are written automatically into `output_app/` during conversation.
3. **Advanced Integration Tests**: Complete Step 6 of the NoteKeeper application roadmap (`test_cli.py`) to fully verify end-to-end user flows.
