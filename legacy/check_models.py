from google import genai
import os

# Paste your key here again

client = genai.Client(api_key="AIzaSyBpxo3aTP2EglSeihClp7Wus0ip7UR-TzA")

print("--- Checking Available Models ---")
try:
    print("Testing gemini-2.5-flash...")
    res = client.models.generate_content(model="gemini-2.5-flash", contents="hello")
    print(f"SUCCESS: {res.text.strip()}")
except Exception as e:
    print(f"FAILED gemini-2.5-flash: {e}")

try:
    print("Testing gemini-2.0-flash...")
    res = client.models.generate_content(model="gemini-2.0-flash", contents="hello")
    print(f"SUCCESS: {res.text.strip()}")
except Exception as e:
    print(f"FAILED gemini-2.0-flash: {e}")
