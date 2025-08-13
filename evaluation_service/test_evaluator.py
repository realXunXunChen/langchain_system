import requests
import json

url = "http://localhost:8004/evaluate/faithfulness"

headers = {
    'Content-Type': 'application/json'
}

# In this test case, the prediction makes a claim not supported by the context.
data = {
    "question": "What is the capital of France?",
    "context": "France is a country in Western Europe. It is known for its cuisine and art.",
    "prediction": "The capital of France is Paris, which is famous for the Eiffel Tower."
}

try:
    print("Sending evaluation request...")
    response = requests.post(url, headers=headers, data=json.dumps(data))
    response.raise_for_status()  # Raise an exception for bad status codes
    
    print("--- SUCCESS ---")
    result = response.json()
    print(json.dumps(result, indent=2, ensure_ascii=False))
    
    # Check the structured result from the evaluator
    eval_result = result.get('evaluation_result', {})
    if eval_result.get('value') == 'N' or eval_result.get('score') == 0:
        print("\nTest PASSED: The evaluator correctly identified the prediction as not faithful.")
    else:
        print("\nTest FAILED: The evaluator did not correctly identify the lack of faithfulness.")
        print(f"Full result: {result}")

except requests.exceptions.HTTPError as http_err:
    print(f"--- HTTP ERROR ---")
    print(f"Status Code: {http_err.response.status_code}")
    print(f"Response: {http_err.response.text}")
except Exception as e:
    print("--- FAILED ---")
    print(f"An error occurred: {e}")

