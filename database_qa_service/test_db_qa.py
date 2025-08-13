import requests
import json

url = "http://localhost:8005/query"

headers = {
    'Content-Type': 'application/json'
}

data = {
    "question": "Who has the highest salary?"
}

try:
    print("Sending database query request...")
    response = requests.post(url, headers=headers, data=json.dumps(data))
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
