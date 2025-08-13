import os
import litellm

# Set the API key directly in the script for this test
litellm.api_key = "ms-574379ba-cd23-4afb-a6a3-44dadccfdac5"

# Set the model name and API base
model = "openai/Qwen/Qwen3-Coder-480B-A35B-Instruct"
api_base = "https://api-inference.modelscope.cn/v1"

messages = [
    {"role": "user", "content": "Say this is a test"}
]

try:
    print(f"Attempting to call model: {model}")
    response = litellm.completion(
        model=model,
        messages=messages,
        api_base=api_base
    )
    print("\n--- SUCCESS ---")
    print(response)
except Exception as e:
    print("\n--- FAILED ---")
    print(f"An error occurred: {e}")

