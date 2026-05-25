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

---

## 3. Current Active Codebase State

* **`main.py` (Root)**: A stateful, multi-agent cooperative chat REPL that acts as an interactive software development planner and simulator.
* **`llm_client.py`**: Handles API key detection, unified Google Gemini / Ollama fallback, stateful session histories, and robust system instruction management.
* **`output_app/`**: Subfolder where the generated NoteKeeper target CLI application (`db.py`, `cli.py`, `backend.py`, `main.py`, `ui.py`) is located. All import bugs and database initialization errors inside the NoteKeeper target app have been completely resolved and verified.

---

## 4. Open Objectives & Next Steps (For Future AI Assistants)

If the user requests additional features or improvements, the next assistant should focus on:
1. **Expanding Specialists**: Creating system instructions for additional specialist roles (e.g., QA Engineers, DevOps Experts, Cart Engineers) to expand the simulation.
2. **File Writing Integration**: Integrating code generation from the interactive Specialists so they can directly write the drafted modules into files inside `output_app/` dynamically as you chat.
3. **Advanced Integration Tests**: Finishing Step 6 of the `output_app` roadmap (`test_cli.py`) to verify the generated e-commerce or notekeeper target applications.
