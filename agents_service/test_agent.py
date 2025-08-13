import requests
import json

url = "http://localhost:8009/agent_execute"

headers = {
    'Content-Type': 'application/json'
}

data = {
    "query": "Summarize the following text: LangChain is a framework for developing applications powered by language models. It enables applications that are: Data-aware: connect a language model to other sources of data. Agentic: allow a language model to interact with its environment. As an open-source project, LangChain has a vibrant community of developers and contributors.",
    "session_id": "test_session_1"
}

try:
    print("Sending agent execution request...")
    response = requests.post(url, headers=headers, data=json.dumps(data))
    response.raise_for_status()  # Raise an exception for bad status codes
    
    print("--- SUCCESS ---")
    print(json.dumps(response.json(), indent=2, ensure_ascii=False))

except requests.exceptions.HTTPError as http_err:
    print(f"--- HTTP ERROR ---")
    print(f"Status Code: {http_err.response.status_code}")
    print(f"Response: {http_err.response.text}")
except Exception as e:
    print("--- FAILED ---")
    print(f"An error occurred: {e}")

# Test a second query in the same session
print("\n--- Testing follow-up query in same session ---")
data_followup = {
    "query": "Can you also extract any technical terms from that summary?",
    "session_id": "test_session_1"
}

try:
    print("Sending follow-up agent execution request...")
    response = requests.post(url, headers=headers, data=json.dumps(data_followup))
    response.raise_for_status()  # Raise an exception for bad status codes
    
    print("--- SUCCESS ---")
    print(json.dumps(response.json(), indent=2, ensure_ascii=False))

except requests.exceptions.HTTPError as http_err:
    print(f"--- HTTP ERROR ---")
    print(f"Status Code: {http_err.response.status_code}")
    print(f"Response: {http_err.response.text}")
except Exception as e:
    print("--- FAILED ---")
    print(f"An error occurred: {e}")
