from openai import OpenAI

# This client points to the LiteLLM proxy running locally.
# All microservices will use this client to communicate with the LLM gateway.
# client = OpenAI(
#     api_key="sk-yA0kvtU5_bx34Eyr-B_4Xg", # The virtual key for the proxy
#     base_url="http://localhost:4000"
# )

client = OpenAI(
    api_key="sk-spYyZNLKiJgI1gi4Ithu0w", # The virtual key for the proxy
    base_url="http://localhost:4000/v1"
)

def get_completion(model_alias: str, messages: list):
    """
    A centralized function to call the LLM via the local proxy.
    
    Args:
        model_alias (str): The model alias to use (e.g., 'ms-qwen-coder').
        messages (list): The list of messages for the conversation.

    Returns:
        The response from the LLM.
    """
    try:
        # The model name here should match the 'model_name' in the proxy's config
        response = client.chat.completions.create(
            model=model_alias,
            messages=messages
        )
        return response
    except Exception as e:
        print(f"LLM call via proxy failed: {e}")
        raise

if __name__=="__main__":
    model_name = "qwen-local"
    message = "hello"
    get_completion(model_alias=model_name,messages=message)