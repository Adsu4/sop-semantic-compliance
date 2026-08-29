import requests
import json
import base64

OLLAMA_URL = "http://localhost:11434/api/generate"
MODEL_NAME = "gemma3:4b"

prompt = """
Analyze this image. You are monitoring a manufacturing process. The remaining sequence of tasks is:
1. Billet Transport
2. Upset Forging (Flattening)
3. Piercing Preparation
4. Core Punching

Is one of these tasks actively happening right now? If yes, reply with the task index (1 to 4). If no task is happening, reply with 0. Reply strictly in JSON format: {"occurring_step_index": [number], "summary": "..."}
"""

print("Testing Ollama API...")
resp = requests.post(OLLAMA_URL, json={
    "model": MODEL_NAME,
    "prompt": prompt,
    "stream": False,
    "options": {"temperature": 0.0},
    "format": "json"
})
print("STATUS CODE:", resp.status_code)
if resp.status_code == 200:
    print("RESPONSE:", resp.json().get("response", ""))
else:
    print("ERROR:", resp.text)
