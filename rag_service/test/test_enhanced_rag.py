import requests
import json
import os

# Test document upload
upload_url = "http://localhost:8002/upload"
query_url = "http://localhost:8002/query"

# Test with a text file
file_path = "G:/Application/my_script/work/qwen_code/langchain_system/rag_service/test_doc.txt"

print("Testing document upload...")
try:
    with open(file_path, 'rb') as f:
        files = {'file': (os.path.basename(file_path), f, 'text/plain')}
        response = requests.post(upload_url, files=files)
        response.raise_for_status()  # Raise an exception for bad status codes

        print("--- UPLOAD SUCCESS ---")
        print(response.json())

except requests.exceptions.HTTPError as http_err:
    print(f"--- HTTP ERROR ---")
    print(f"Status Code: {http_err.response.status_code}")
    print(f"Response: {http_err.response.text}")
except Exception as e:
    print("--- UPLOAD FAILED ---")
    print(f"An error occurred: {e}")

# Test querying
print("\nTesting document query...")
headers = {
    'Content-Type': 'application/json'
}

data = {
    "question": "What system is this document about?"
}

try:
    response = requests.post(query_url, headers=headers, data=json.dumps(data))
    response.raise_for_status()  # Raise an exception for bad status codes
    
    print("--- QUERY SUCCESS ---")
    result = response.json()
    print(f"Answer: {result['answer']}")
    print(f"Sources: {len(result['source_documents'])} documents")

except requests.exceptions.HTTPError as http_err:
    print(f"--- HTTP ERROR ---")
    print(f"Status Code: {http_err.response.status_code}")
    print(f"Response: {http_err.response.text}")
except Exception as e:
    print("--- QUERY FAILED ---")
    print(f"An error occurred: {e}")