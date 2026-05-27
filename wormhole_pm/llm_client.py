import os
import json
import logging
from typing import List, Dict, Any, Optional

# Setup logging
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger("WormholePM.LLMClient")

class LLMClient:
    """
    Unified LLM Client that wraps google-genai and local Ollama.
    Automatically detects working API keys and falls back to Ollama.
    """
    def __init__(self, provider: Optional[str] = None, model: Optional[str] = None):
        self.provider = provider  # 'gemini' or 'ollama'
        self.model = model
        self.gemini_client = None
        self.ollama_installed = False

        # Attempt to import libraries
        try:
            from google import genai
            from google.genai import types
            self.genai = genai
            self.types = types
        except ImportError:
            self.genai = None
            self.types = None

        try:
            import ollama
            self.ollama = ollama
            self.ollama_installed = True
        except ImportError:
            self.ollama = None

        # Autodetect provider and models
        self._detect_provider_and_model()

    def _detect_provider_and_model(self):
        # 1. Check Gemini key in environment or local config
        gemini_key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
        
        # If no explicit provider is requested, let's try Gemini first if key is present
        if (self.provider == "gemini" or (not self.provider and gemini_key)) and self.genai:
            try:
                # Test the key quickly with a lightweight generation call to ensure active quota
                client = self.genai.Client(api_key=gemini_key)
                client.models.generate_content(model="gemini-2.5-flash", contents="Ping")
                self.gemini_client = client
                self.provider = "gemini"
                if not self.model:
                    self.model = "gemini-2.5-flash"
                logger.info(f"Connected successfully to Google Gemini. Using model: {self.model}")
                return
            except Exception as e:
                logger.warning(f"Failed to connect to Google Gemini (key might be invalid/revoked): {e}")
                logger.info("Falling back to local Ollama...")

        # 2. Fall back to Ollama
        if self.ollama_installed:
            try:
                self.provider = "ollama"
                # Detect downloaded models
                models_info = self.ollama.list()
                downloaded_models = [m.get('model') or m.get('name') for m in models_info.get('models', [])]
                
                # Check for Qwen Coder first, as it's excellent for coding
                preferred_coder = "qwen2.5-coder:7b-instruct-q4_K_M"
                fallback_preferred = ["qwen2.5-coder:latest", "llama3:latest", "llama3.2:latest", "gemma4:26b"]
                
                if not self.model:
                    if preferred_coder in downloaded_models:
                        self.model = preferred_coder
                    else:
                        found_model = None
                        for pref in fallback_preferred:
                            if pref in downloaded_models:
                                found_model = pref
                                break
                        self.model = found_model or (downloaded_models[0] if downloaded_models else "llama3")
                
                logger.info(f"Using local Ollama. Connected models: {downloaded_models}. Current active model: {self.model}")
                return
            except Exception as e:
                logger.error(f"Failed to list local Ollama models: {e}")
        
        # 3. Final default fallback
        if self.provider == "gemini":
            logger.warning("No working provider found, defaulting to simulated/dry-run mode using local variables.")
        else:
            self.provider = "ollama"
            self.model = "llama3"
            logger.warning(f"No active provider detected. Defaulting to Ollama with model: {self.model}")

    def get_model_for_domain(self, domain: str) -> str:
        """
        Returns the best matching model for the specified domain/task based on config preferences.
        """
        if self.provider == "gemini":
            try:
                from .config import GEMINI_DOMAIN_MODELS, DEFAULT_GEMINI_MODEL
                return GEMINI_DOMAIN_MODELS.get(domain, GEMINI_DOMAIN_MODELS.get("default", DEFAULT_GEMINI_MODEL))
            except ImportError:
                return self.model
        else:
            try:
                from .config import OLLAMA_DOMAIN_MODELS, DEFAULT_OLLAMA_MODEL
                # Get list of downloaded models
                downloaded = []
                if self.ollama_installed:
                    try:
                        models_info = self.ollama.list()
                        downloaded = [m.get('model') or m.get('name') for m in models_info.get('models', [])]
                    except Exception:
                        pass
                
                preferred = OLLAMA_DOMAIN_MODELS.get(domain, OLLAMA_DOMAIN_MODELS.get("default", []))
                for model_name in preferred:
                    if model_name in downloaded:
                        return model_name
                    # Try base-name match (e.g. 'llama3.2' matches 'llama3.2:latest')
                    normalized_pref = model_name.split(':')[0]
                    for d_model in downloaded:
                        if d_model.split(':')[0] == normalized_pref:
                            return d_model
                
                # If no matches found, use default or first available model
                if downloaded:
                    return downloaded[0]
                return DEFAULT_OLLAMA_MODEL
            except ImportError:
                return self.model

    def generate_content(self, prompt: str, system_instruction: Optional[str] = None, json_mode: bool = False, domain: Optional[str] = None) -> str:
        """
        Sends a single generation request to the selected LLM provider.
        Supports automatic run-time fallback to Ollama if Gemini fails.
        """
        target_model = self.get_model_for_domain(domain) if domain else self.model
        
        if self.provider == "gemini" and self.gemini_client:
            try:
                config_args = {}
                if system_instruction:
                    config_args["system_instruction"] = system_instruction
                if json_mode:
                    config_args["response_mime_type"] = "application/json"

                config = self.types.GenerateContentConfig(**config_args) if config_args else None
                response = self.gemini_client.models.generate_content(
                    model=target_model,
                    contents=prompt,
                    config=config
                )
                return response.text.strip()
            except Exception as e:
                logger.warning(f"Gemini API generation error on model {target_model}: {e}")
                logger.info("Automatically falling back to local Ollama mid-execution...")
                # Switch client provider globally and re-resolve model
                self.provider = "ollama"
                self.model = self.get_model_for_domain("default")
                target_model = self.get_model_for_domain(domain) if domain else self.model
                # Fall through to Ollama implementation below
            
        # Ollama implementation
        if True:
            try:
                messages = []
                if system_instruction:
                    messages.append({"role": "system", "content": system_instruction})
                messages.append({"role": "user", "content": prompt})

                options = {}
                if json_mode:
                    options["format"] = "json"

                response = self.ollama.chat(
                    model=target_model,
                    messages=messages,
                    format="json" if json_mode else None
                )
                if hasattr(response, 'message'):
                    return response.message.content.strip()
                return response['message']['content'].strip()
            except Exception as e:
                logger.error(f"Ollama local generation error on model {target_model}: {e}")
                raise e

    def create_chat(self, system_instruction: Optional[str] = None, domain: Optional[str] = None, history: Optional[List[Dict[str, str]]] = None) -> 'UnifiedChatSession':
        """
        Creates a new stateful chat session.
        """
        return UnifiedChatSession(self, system_instruction, domain=domain, history=history)


class UnifiedChatSession:
    """
    Maintains a chat context history for either Gemini or Ollama.
    """
    def __init__(self, client: LLMClient, system_instruction: Optional[str] = None, domain: Optional[str] = None, history: Optional[List[Dict[str, str]]] = None):
        self.client = client
        self.system_instruction = system_instruction
        self.history: List[Dict[str, str]] = history or []
        
        # Determine the model for this chat session
        self.model = self.client.get_model_for_domain(domain) if domain else self.client.model
        
        # If there is a system instruction and no history, record it for Ollama
        if not history and self.system_instruction and self.client.provider == "ollama":
            # For Ollama we keep the system instruction at the very beginning of message history
            self.history.append({"role": "system", "content": self.system_instruction})
        
        # If Gemini, initialize real chat if possible
        self.gemini_chat = None
        if self.client.provider == "gemini" and self.client.gemini_client:
            config_args = {}
            if self.system_instruction:
                config_args["system_instruction"] = self.system_instruction
            
            config = self.client.types.GenerateContentConfig(**config_args) if config_args else None
            
            try:
                gemini_history = []
                if history:
                    for msg in history:
                        if msg["role"] == "system":
                            continue
                        role = "user" if msg["role"] == "user" else "model"
                        gemini_history.append(
                            self.client.types.Content(
                                role=role,
                                parts=[self.client.types.Part.from_text(text=msg["content"])]
                            )
                        )
                self.gemini_chat = self.client.gemini_client.chats.create(
                    model=self.model,
                    config=config,
                    history=gemini_history
                )
            except Exception as ex:
                logger.warning(f"Failed to load chat history in Gemini SDK: {ex}. Recreating clean chat.")
                self.gemini_chat = self.client.gemini_client.chats.create(
                    model=self.model,
                    config=config
                )

    def send_message(self, message: str, json_mode: bool = False) -> str:
        """
        Sends a message in the stateful chat session and appends it to history.
        Supports automatic run-time fallback to Ollama if Gemini fails.
        """
        if self.client.provider == "gemini" and self.gemini_chat:
            try:
                # Note: google-genai SDK handles history automatically inside gemini_chat
                config_args = {}
                if json_mode:
                    config_args["response_mime_type"] = "application/json"
                if self.system_instruction:
                    config_args["system_instruction"] = self.system_instruction
                
                config = self.client.types.GenerateContentConfig(**config_args) if config_args else None
                response = self.gemini_chat.send_message(message, config=config)
                self.history.append({"role": "user", "content": message})
                self.history.append({"role": "assistant", "content": response.text})
                return response.text.strip()
            except Exception as e:
                logger.warning(f"Gemini Chat Error on model {self.model}: {e}")
                logger.info("Automatically falling back to local Ollama mid-session...")
                # Re-route client and session to Ollama
                self.client.provider = "ollama"
                
                domain = "default"
                if "pro" in self.model:
                    domain = "planning"
                elif "flash" in self.model:
                    domain = "coding"
                
                self.model = self.client.get_model_for_domain(domain)
                
                # Sync session history format for Ollama
                new_history = []
                if self.system_instruction:
                    new_history.append({"role": "system", "content": self.system_instruction})
                new_history.extend(self.history)
                self.history = new_history
                # Fall through to Ollama implementation below
                
        # Ollama stateful implementation
        if True:
            try:
                self.history.append({"role": "user", "content": message})
                
                # Check model format support
                response = self.client.ollama.chat(
                    model=self.model,
                    messages=self.history,
                    format="json" if json_mode else None
                )
                
                if hasattr(response, 'message'):
                    content = response.message.content.strip()
                else:
                    content = response['message']['content'].strip()
                
                self.history.append({"role": "assistant", "content": content})
                return content
            except Exception as e:
                logger.error(f"Ollama Chat Error on model {self.model}: {e}")
                raise e


