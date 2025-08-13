import litellm
import uvicorn

# This is a simple script to start the LiteLLM proxy
# In a real application, you would likely have more configuration options.

if __name__ == "__main__":
    # The command to run the proxy is typically done via the CLI,
    # but we can also do it programmatically if needed.
    # This script is more for demonstration.
    # The actual proxy will be started using the command line.
    print("This script is a placeholder for the LiteLLM gateway.")
    print("To start the gateway, run the following command in your terminal:")
    print("litellm --config config.yaml")

    # Example of how you might programmatically start it (though CLI is preferred)
    # litellm.proxy(config="G:/Application/my_script/work/qwen_code/langchain_system/llm_gateway/config.yaml")
