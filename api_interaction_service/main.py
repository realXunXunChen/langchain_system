from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
import sys
import os
import requests
import json
import logging
from functools import lru_cache
from time import time

# Add the parent directory to the path to allow imports
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from langchain.agents import AgentExecutor, create_openai_tools_agent
from langchain_core.prompts import ChatPromptTemplate
from langchain_community.agent_toolkits.openapi.spec import reduce_openapi_spec
from langchain.tools import tool  # Import the tool decorator
from langchain_openai import ChatOpenAI

app = FastAPI()

# --- Logging Setup ---
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# --- Rate Limiting Variables ---
last_request_time = {}
min_request_interval = 1.0  # Minimum time between requests in seconds

# --- LLM Wrapper for LangChain ---
llm = ChatOpenAI(
    model_name="ms-qwen-coder",
    openai_api_key="sk-yA0kvtU5_bx34Eyr-B_4Xg",  # Virtual key
    openai_api_base="http://localhost:4000/v1",  # Points to our proxy
    temperature=0
)

# --- Custom Requests Tools ---
@tool
def get_request(url: str, params: str = "{}") -> str:
    """Sends a GET request to the specified URL with optional parameters (as a JSON string) and returns the response text."""
    try:
        # Rate limiting
        current_time = time()
        if url in last_request_time and current_time - last_request_time[url] < min_request_interval:
            sleep_time = min_request_interval - (current_time - last_request_time[url])
            logger.info(f"Rate limiting: sleeping for {sleep_time:.2f} seconds")
            import time
            time.sleep(sleep_time)
        
        parsed_params = json.loads(params) if isinstance(params, str) else params
        logger.info(f"Making GET request to {url} with params: {parsed_params}")
        response = requests.get(url, params=parsed_params, timeout=30)
        response.raise_for_status()
        last_request_time[url] = time()
        return response.text
    except Exception as e:
        logger.error(f"Error during GET request to {url}: {e}")
        return f"Error during GET request: {e}"

@tool
def post_request(url: str, data: str = "{}", json_data: str = "{}") -> str:
    """Sends a POST request to the specified URL with optional data (as a JSON string) or JSON data (as a JSON string) and returns the response text."""
    try:
        # Rate limiting
        current_time = time()
        if url in last_request_time and current_time - last_request_time[url] < min_request_interval:
            sleep_time = min_request_interval - (current_time - last_request_time[url])
            logger.info(f"Rate limiting: sleeping for {sleep_time:.2f} seconds")
            import time
            time.sleep(sleep_time)
        
        parsed_data = json.loads(data) if isinstance(data, str) else data
        parsed_json_data = json.loads(json_data) if isinstance(json_data, str) else json_data
        logger.info(f"Making POST request to {url} with data: {parsed_data} and json_data: {parsed_json_data}")
        response = requests.post(url, data=parsed_data, json=parsed_json_data, timeout=30)
        response.raise_for_status()
        last_request_time[url] = time()
        return response.text
    except Exception as e:
        logger.error(f"Error during POST request to {url}: {e}")
        return f"Error during POST request: {e}"

@tool
def put_request(url: str, data: str = "{}", json_data: str = "{}") -> str:
    """Sends a PUT request to the specified URL with optional data (as a JSON string) or JSON data (as a JSON string) and returns the response text."""
    try:
        # Rate limiting
        current_time = time()
        if url in last_request_time and current_time - last_request_time[url] < min_request_interval:
            sleep_time = min_request_interval - (current_time - last_request_time[url])
            logger.info(f"Rate limiting: sleeping for {sleep_time:.2f} seconds")
            import time
            time.sleep(sleep_time)
        
        parsed_data = json.loads(data) if isinstance(data, str) else data
        parsed_json_data = json.loads(json_data) if isinstance(json_data, str) else json_data
        logger.info(f"Making PUT request to {url} with data: {parsed_data} and json_data: {parsed_json_data}")
        response = requests.put(url, data=parsed_data, json=parsed_json_data, timeout=30)
        response.raise_for_status()
        last_request_time[url] = time()
        return response.text
    except Exception as e:
        logger.error(f"Error during PUT request to {url}: {e}")
        return f"Error during PUT request: {e}"

@tool
def delete_request(url: str) -> str:
    """Sends a DELETE request to the specified URL and returns the response text."""
    try:
        # Rate limiting
        current_time = time()
        if url in last_request_time and current_time - last_request_time[url] < min_request_interval:
            sleep_time = min_request_interval - (current_time - last_request_time[url])
            logger.info(f"Rate limiting: sleeping for {sleep_time:.2f} seconds")
            import time
            time.sleep(sleep_time)
        
        logger.info(f"Making DELETE request to {url}")
        response = requests.delete(url, timeout=30)
        response.raise_for_status()
        last_request_time[url] = time()
        return response.text
    except Exception as e:
        logger.error(f"Error during DELETE request to {url}: {e}")
        return f"Error during DELETE request: {e}"

# --- Load OpenAPI Specs (for context, not direct tool creation) ---
# Using a public weather API as an example
api_specs = {
    "weatherapi": "https://www.weatherapi.com/docs/weather.json",
    "restcountries": "https://restcountries.com/v3.1/all?fields=name,capital,population"
}

api_spec_texts = {}

for api_name, spec_url in api_specs.items():
    try:
        logger.info(f"Loading OpenAPI spec from {spec_url}")
        response = requests.get(spec_url, timeout=30)
        response.raise_for_status()
        raw_spec = response.json()
        api_spec_texts[api_name] = reduce_openapi_spec(raw_spec).to_text()  # Convert to text for prompt
    except Exception as e:
        logger.error(f"Failed to load or parse OpenAPI spec from {spec_url}: {e}")
        api_spec_texts[api_name] = f"No OpenAPI specification loaded for {api_name}."

# Combine all specs
combined_spec_text = "\n\n".join([f"{name} API Specification:\n{spec}" for name, spec in api_spec_texts.items()])

# --- API Agent ---
# Provide the custom tools to the agent
api_tools = [
    get_request,
    post_request,
    put_request,
    delete_request
]

prompt = ChatPromptTemplate.from_messages([
    ("system", f"You are an agent that can interact with APIs. Use the provided tools to answer questions. The API specifications are as follows: {combined_spec_text}"),
    ("user", "{input}"),
    ("placeholder", "{agent_scratchpad}"),
])

agent = create_openai_tools_agent(llm, api_tools, prompt)
api_agent_executor = AgentExecutor(agent=agent, tools=api_tools, verbose=True, handle_parsing_errors=True)

# --- Request Body ---
class APIRequest(BaseModel):
    query: str

# --- API Endpoint ---
@app.post("/interact")
async def interact_with_api(request: APIRequest):
    if not api_agent_executor:
        raise HTTPException(status_code=500, detail="API Agent not initialized. Check OpenAPI spec loading.")
    
    try:
        response = api_agent_executor.invoke({"input": request.query})
        return {"answer": response.get("output")}
    except Exception as e:
        logger.error(f"API interaction failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8007)