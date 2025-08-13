import requests
import json
import sys

# Configure stdout to use UTF-8 encoding
sys.stdout.reconfigure(encoding='utf-8')

# Test the health endpoint
health_url = "http://localhost:8093/health"
print("Testing health endpoint...")
try:
    response = requests.get(health_url)
    response.raise_for_status()
    print("--- HEALTH CHECK SUCCESS ---")
    print(response.json())
except Exception as e:
    print(f"--- HEALTH CHECK FAILED ---")
    print(f"An error occurred: {e}")

print("\n" + "="*50 + "\n")

# Test the analyze endpoint
analyze_url = "http://localhost:8093/analyze"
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

print("Testing analyze endpoint...")
try:
    response = requests.post(analyze_url, headers=headers, data=json.dumps(data))
    response.raise_for_status()
    print("--- ANALYSIS SUCCESS ---")
    result = response.json()
    print("Answer:", result["answer"])
except Exception as e:
    print(f"--- ANALYSIS FAILED ---")
    print(f"An error occurred: {e}")

print("\n" + "="*50 + "\n")

# Test the MCP endpoint
mcp_url = "http://localhost:8093/mcp"
print("Testing MCP endpoint...")
try:
    # Test tools/list
    mcp_request = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "tools/list"
    }
    
    response = requests.post(mcp_url, headers=headers, data=json.dumps(mcp_request))
    response.raise_for_status()
    print("--- MCP TOOLS/LIST SUCCESS ---")
    result = response.json()
    print("Tools:", json.dumps(result, indent=2))
    
except Exception as e:
    print(f"--- MCP TEST FAILED ---")
    print(f"An error occurred: {e}")