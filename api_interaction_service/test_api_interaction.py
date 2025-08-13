import requests
import json

url = "http://localhost:8007/interact"

headers = {
    'Content-Type': 'application/json'
}

data = {
    "query": "What is the current weather in Beijing? Use the weather API."
}

try:
    print("Sending API interaction request for weather...")
    response = requests.post(url, headers=headers, data=json.dumps(data))
    response.raise_for_status()  # Raise an exception for bad status codes
    
    print("--- WEATHER REQUEST SUCCESS ---")
    print(json.dumps(response.json(), indent=2, ensure_ascii=False))

except requests.exceptions.HTTPError as http_err:
    print(f"--- HTTP ERROR ---")
    print(f"Status Code: {http_err.response.status_code}")
    print(f"Response: {http_err.response.text}")
except Exception as e:
    print("--- FAILED ---")
    print(f"An error occurred: {e}")

# Test with a different API
print("\n--- Testing with REST Countries API ---")
data_countries = {
    "query": "Find information about France. What is its capital and population?"
}

try:
    print("Sending API interaction request for country information...")
    response = requests.post(url, headers=headers, data=json.dumps(data_countries))
    response.raise_for_status()  # Raise an exception for bad status codes
    
    print("--- COUNTRY REQUEST SUCCESS ---")
    print(json.dumps(response.json(), indent=2, ensure_ascii=False))

except requests.exceptions.HTTPError as http_err:
    print(f"--- HTTP ERROR ---")
    print(f"Status Code: {http_err.response.status_code}")
    print(f"Response: {http_err.response.text}")
except Exception as e:
    print("--- FAILED ---")
    print(f"An error occurred: {e}")