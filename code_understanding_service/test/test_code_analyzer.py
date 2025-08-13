import requests
import json
import sys

# Configure stdout to use UTF-8 encoding
sys.stdout.reconfigure(encoding='utf-8')

url = "http://localhost:8006/analyze"

headers = {
    'Content-Type': 'application/json'
}

code_snippet = """
def fibonacci(n):
    a, b = 0, 1
    for _ in range(n):
        yield a
        a, b = b, a + b
"""

data = {
    "code": code_snippet,
    "question": "What does this Python code do?"
}

try:
    print("Sending code analysis request...")
    response = requests.post(url, headers=headers, data=json.dumps(data))
    response.raise_for_status()  # Raise an exception for bad status codes
    
    print("--- SUCCESS ---")
    result = response.json()
    print("Answer:", result["answer"])

except requests.exceptions.HTTPError as http_err:
    print(f"--- HTTP ERROR ---")
    print(f"Status Code: {http_err.response.status_code}")
    print(f"Response: {http_err.response.text}")
except Exception as e:
    print("--- FAILED ---")
    print(f"An error occurred: {e}")
