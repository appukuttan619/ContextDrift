from google import genai
import os

# Paste your key here again

client = genai.Client(api_key="AIzaSyDv3N0Tj0Atlae4H7TNz6vEQBXK8_HuG4o")

print("--- Checking Available Models ---")
try:
    # This lists all models your key can access
    for model in client.models.list():
        if "gemini" in model.name:
            print(f"AVAILABLE: {model.name}")
            
except Exception as e:
    print(f"CRITICAL ERROR: {e}")
