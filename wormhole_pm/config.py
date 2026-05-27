# wormhole_pm/config.py

# --- MODEL DEFINITIONS ---
# Define the preferred models for different domains/tasks.
# The system automatically scans your environment (either Gemini API or locally downloaded Ollama models)
# and dynamically routes each agent to the best available expert.

# General fallback defaults if domain-specific routing is not applicable
DEFAULT_GEMINI_MODEL = "gemini-2.5-flash"
DEFAULT_OLLAMA_MODEL = "llama3.2:latest"  # Ultra-lightweight default perfect for RTX 2050 (4GB VRAM)

# Domain-specific model preference mapping for Gemini
GEMINI_DOMAIN_MODELS = {
    "planning": "gemini-2.5-flash",  # General-purpose planner/architect
    "coding": "gemini-2.5-flash",    # Coding specialists
    "security": "gemini-2.5-flash",  # Auth & security specialists
    "testing": "gemini-2.5-flash",   # QA & unit testing specialists
    "default": "gemini-2.5-flash"
}

# Domain-specific model preference mapping for local Ollama
# The system will automatically scan your local Ollama models on boot
# and use the first matching model from the lists below that is actually downloaded.
# NOTE: For RTX 2050 (4GB VRAM), we highly prioritize lightweight models (1.5B, 3B, and 4-bit 7B Q4)
# so they run completely inside GPU VRAM at maximum speeds.
OLLAMA_DOMAIN_MODELS = {
    "planning": [
        "llama3.2:latest",                     # 3B model (Perfect for 4GB VRAM, fast and smart)
        "llama3.2:3b",
        "llama3:latest",                       # 8B model (Standard)
        "SmolLM2:latest"                       # 1.7B model (Ultra-fast planning fallback)
    ],
    "coding": [
        "qwen2.5-coder:7b-instruct-q4_K_M",    # 7B 4-bit quantized (Excellent coder, fits VRAM)
        "qwen2.5-coder:3b",                    # 3B coder (Highly recommended for RTX 2050)
        "qwen2.5-coder:1.5b",                  # 1.5B coder (Lightning-fast on RTX 2050)
        "deepseek-coder:latest",
        "qwen2.5-coder:latest"
    ],
    "security": [
        "qwen2.5-coder:7b-instruct-q4_K_M",
        "qwen2.5-coder:3b",
        "llama3.2:latest"
    ],
    "testing": [
        "qwen2.5-coder:7b-instruct-q4_K_M",
        "qwen2.5-coder:3b",
        "deepseek-coder:latest"
    ],
    "default": [
        "llama3.2:latest",
        "qwen2.5-coder:7b-instruct-q4_K_M",
        "llama3:latest"
    ]
}
