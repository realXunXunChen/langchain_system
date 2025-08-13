import requests
import json
import os

url = "http://localhost:8002/upload"
file_path = "G:/Application/my_script/work/qwen_code/langchain_system/rag_service/test_doc.txt"

try:
    with open(file_path, 'rb') as f:
        files = {'file': (os.path.basename(file_path), f, 'text/plain')}
        response = requests.post(url, files=files)
        response.raise_for_status()  # Raise an exception for bad status codes

        print("--- SUCCESS ---")
        print(response.json())

except requests.exceptions.HTTPError as http_err:
    print(f"--- HTTP ERROR ---")
    print(f"Status Code: {http_err.response.status_code}")
    print(f"Response: {http_err.response.text}")
except Exception as e:
    print("--- FAILED ---")
    print(f"An error occurred: {e}")
