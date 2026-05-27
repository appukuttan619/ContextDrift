import unittest
import os
import shutil
from wormhole_pm.llm_client import LLMClient
from wormhole_pm.verifier import execute_validation
from wormhole_pm.specialists import SpecialistAgent
from wormhole_pm.orchestrator import MasterAgent

class TestWormholePM(unittest.TestCase):
    def setUp(self):
        # Set up a temporary test workspace inside the projects folder
        self.current_dir = os.path.dirname(os.path.abspath(__file__))
        self.test_workspace = os.path.join(self.current_dir, "test_workspace")
        os.makedirs(self.test_workspace, exist_ok=True)
        
        # Instantiate active client (which uses Ollama or Gemini fallback)
        self.client = LLMClient()

    def tearDown(self):
        # Clean up temporary test workspace
        if os.path.exists(self.test_workspace):
            shutil.rmtree(self.test_workspace)

    def test_llm_client_initialization(self):
        """Verify LLM client initializes and has a valid model selected."""
        self.assertIsNotNone(self.client.provider)
        self.assertIsNotNone(self.client.model)
        self.assertIn(self.client.provider, ["gemini", "ollama"])

    def test_execute_validation_success(self):
        """Verify verification harness successfully executes processes."""
        # Run a simple echo command that exits 0
        report = execute_validation("echo 'Hello World'", cwd=self.test_workspace)
        self.assertTrue(report["success"])
        self.assertEqual(report["exit_code"], 0)
        self.assertIn("Hello World", report["stdout"])

    def test_execute_validation_failure(self):
        """Verify verification harness captures failure outputs."""
        # Run a command that exits with code 1
        report = execute_validation("false", cwd=self.test_workspace)
        self.assertFalse(report["success"])
        self.assertNotEqual(report["exit_code"], 0)

    def test_code_block_extraction(self):
        """Verify SpecialistAgent extracts code blocks robustly."""
        specialist = SpecialistAgent("BackendDeveloper", self.client)
        
        # Test basic triple backticks format
        markdown_text = (
            "Here is the code you requested:\n"
            "```python\n"
            "def test_func():\n"
            "    return 'hello'\n"
            "```\n"
            "Hope this helps!"
        )
        extracted = specialist._extract_code_block(markdown_text)
        self.assertEqual(extracted.strip(), "def test_func():\n    return 'hello'")

        # Test triple backticks without language prefix
        markdown_text_no_lang = (
            "```\n"
            "print('test')\n"
            "```"
        )
        extracted_no_lang = specialist._extract_code_block(markdown_text_no_lang)
        self.assertEqual(extracted_no_lang.strip(), "print('test')")

    def test_master_agent_state_persistence(self):
        """Verify MasterAgent correctly serializes and deserializes its state."""
        master = MasterAgent(self.client, self.test_workspace)
        master.state["project_name"] = "My Test App"
        master.state["project_goal"] = "Build a test app"
        master.state["global_architecture_notes"] = "None"
        master.state["roadmap"] = [
            {
                "id": 1,
                "title": "Setup",
                "description": "Initial setup",
                "file_path": "setup.py",
                "specialist_role": "BackendDeveloper",
                "validation_command": "echo 'ok'",
                "status": "pending",
                "summary": ""
            }
        ]
        
        # Save state
        master.save_state()
        self.assertTrue(os.path.exists(master.state_file))
        
        # Load state in a fresh instance
        new_master = MasterAgent(self.client, self.test_workspace)
        self.assertTrue(new_master.load_state())
        self.assertEqual(new_master.state["project_name"], "My Test App")
        self.assertEqual(new_master.state["project_goal"], "Build a test app")
        self.assertEqual(len(new_master.state["roadmap"]), 1)
        self.assertEqual(new_master.state["roadmap"][0]["title"], "Setup")

    def test_dynamic_model_routing(self):
        """Verify LLMClient dynamically routes models based on domain configurations."""
        client = LLMClient()
        
        # Test routing for coding
        coding_model = client.get_model_for_domain("coding")
        self.assertIsNotNone(coding_model)
        
        # Test routing for planning
        planning_model = client.get_model_for_domain("planning")
        self.assertIsNotNone(planning_model)
        
        # Verify creating chat session with a domain sets the expected model
        chat = client.create_chat(domain="coding")
        self.assertEqual(chat.model, coding_model)
        
        chat_planning = client.create_chat(domain="planning")
        self.assertEqual(chat_planning.model, planning_model)

    def test_runtime_gemini_fallback(self):
        """Verify LLMClient dynamically falls back to Ollama mid-execution if Gemini throws an error."""
        client = LLMClient()
        # Force provider to be gemini and set a dummy gemini client that will crash
        client.provider = "gemini"
        
        class MockGeminiClient:
            class Models:
                def generate_content(self, *args, **kwargs):
                    raise Exception("Simulated Gemini Quota Exceeded or API Drop")
            models = Models()
            
        client.gemini_client = MockGeminiClient()
        
        # Call generate_content. It should crash on Gemini, fall back to Ollama, and succeed!
        res = client.generate_content("Say test", domain="coding")
        self.assertIsNotNone(res)
        self.assertEqual(client.provider, "ollama")  # Should be updated to ollama



if __name__ == "__main__":
    unittest.main()
