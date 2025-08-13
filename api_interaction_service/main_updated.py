import logging
import os
import sys
import asyncio
import json
import time
import requests

# Get the directory of the current script
current_dir = os.path.dirname(os.path.abspath(__file__))

# Configure logging - save logs to the current directory
log_file_path = os.path.join(current_dir, 'api_interaction_service.log')
os.makedirs(os.path.dirname(log_file_path), exist_ok=True)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(log_file_path, encoding='utf-8'),
        logging.StreamHandler(sys.stdout)
    ]
)

logger = logging.getLogger("api_interaction_service")
logger.info("Initializing API Interaction service...")
logger.info(f"Log file location: {log_file_path}")

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from pydantic import BaseModel
import sys
import os

# Add the parent directory to the path to allow imports
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Import RabbitMQ components
try:
    # Try relative import first (for when running as module)
    from .rabbitmq_manager import RabbitMQManager
    RABBITMQ_AVAILABLE = True
    logger.info("RabbitMQ manager is available (relative import)")
except (ImportError, ValueError) as e:
    try:
        # Try absolute import (for when running as script)
        import sys
        import os
        # Add the current directory to sys.path
        current_dir = os.path.dirname(os.path.abspath(__file__))
        if current_dir not in sys.path:
            sys.path.insert(0, current_dir)
        from rabbitmq_manager import RabbitMQManager
        RABBITMQ_AVAILABLE = True
        logger.info("RabbitMQ manager is available (absolute import)")
    except ImportError as e2:
        logger.warning(f"RabbitMQ manager import failed: {e2}")
        RABBITMQ_AVAILABLE = False
        RabbitMQManager = None

if RABBITMQ_AVAILABLE:
    rabbitmq_manager = RabbitMQManager(
        host="101.132.123.161",
        port=5672,
        username="leaves",
        password="cxx159144031"
    )
    try:
        rabbitmq_manager.connect()
        logger.info("RabbitMQ manager connected successfully")
    except Exception as e:
        logger.error(f"RabbitMQ connection failed: {e}")
        RABBITMQ_AVAILABLE = False
else:
    rabbitmq_manager = None

# Import LangChain components (for fallback)
try:
    from langchain.agents import AgentExecutor, create_openai_tools_agent
    from langchain_core.prompts import ChatPromptTemplate
    from langchain_community.agent_toolkits.openapi.spec import reduce_openapi_spec
    from langchain.tools import tool  # Import the tool decorator
    from langchain_openai import ChatOpenAI
    from time import time as current_time
    
    # --- Logging Setup ---
    logging.getLogger(__name__).setLevel(logging.INFO)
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
            current_time_val = current_time()
            if url in last_request_time and current_time_val - last_request_time[url] < min_request_interval:
                sleep_time = min_request_interval - (current_time_val - last_request_time[url])
                logger.info(f"Rate limiting: sleeping for {sleep_time:.2f} seconds")
                import time
                time.sleep(sleep_time)
            
            parsed_params = json.loads(params) if isinstance(params, str) else params
            logger.info(f"Making GET request to {url} with params: {parsed_params}")
            response = requests.get(url, params=parsed_params, timeout=30)
            response.raise_for_status()
            last_request_time[url] = current_time()
            return response.text
        except Exception as e:
            logger.error(f"Error during GET request to {url}: {e}")
            return f"Error during GET request: {e}"
    
    @tool
    def post_request(url: str, data: str = "{}", json_data: str = "{}") -> str:
        """Sends a POST request to the specified URL with optional data (as a JSON string) or JSON data (as a JSON string) and returns the response text."""
        try:
            # Rate limiting
            current_time_val = current_time()
            if url in last_request_time and current_time_val - last_request_time[url] < min_request_interval:
                sleep_time = min_request_interval - (current_time_val - last_request_time[url])
                logger.info(f"Rate limiting: sleeping for {sleep_time:.2f} seconds")
                import time
                time.sleep(sleep_time)
            
            parsed_data = json.loads(data) if isinstance(data, str) else data
            parsed_json_data = json.loads(json_data) if isinstance(json_data, str) else json_data
            logger.info(f"Making POST request to {url} with data: {parsed_data} and json_data: {parsed_json_data}")
            response = requests.post(url, data=parsed_data, json=parsed_json_data, timeout=30)
            response.raise_for_status()
            last_request_time[url] = current_time()
            return response.text
        except Exception as e:
            logger.error(f"Error during POST request to {url}: {e}")
            return f"Error during POST request: {e}"
    
    @tool
    def put_request(url: str, data: str = "{}", json_data: str = "{}") -> str:
        """Sends a PUT request to the specified URL with optional data (as a JSON string) or JSON data (as a JSON string) and returns the response text."""
        try:
            # Rate limiting
            current_time_val = current_time()
            if url in last_request_time and current_time_val - last_request_time[url] < min_request_interval:
                sleep_time = min_request_interval - (current_time_val - last_request_time[url])
                logger.info(f"Rate limiting: sleeping for {sleep_time:.2f} seconds")
                import time
                time.sleep(sleep_time)
            
            parsed_data = json.loads(data) if isinstance(data, str) else data
            parsed_json_data = json.loads(json_data) if isinstance(json_data, str) else json_data
            logger.info(f"Making PUT request to {url} with data: {parsed_data} and json_data: {parsed_json_data}")
            response = requests.put(url, data=parsed_data, json=parsed_json_data, timeout=30)
            response.raise_for_status()
            last_request_time[url] = current_time()
            return response.text
        except Exception as e:
            logger.error(f"Error during PUT request to {url}: {e}")
            return f"Error during PUT request: {e}"
    
    @tool
    def delete_request(url: str) -> str:
        """Sends a DELETE request to the specified URL and returns the response text."""
        try:
            # Rate limiting
            current_time_val = current_time()
            if url in last_request_time and current_time_val - last_request_time[url] < min_request_interval:
                sleep_time = min_request_interval - (current_time_val - last_request_time[url])
                logger.info(f"Rate limiting: sleeping for {sleep_time:.2f} seconds")
                import time
                time.sleep(sleep_time)
            
            logger.info(f"Making DELETE request to {url}")
            response = requests.delete(url, timeout=30)
            response.raise_for_status()
            last_request_time[url] = current_time()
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
    
    LANGCHAIN_AVAILABLE = True
    logger.info("LangChain components initialized successfully")
except Exception as e:
    logger.warning(f"LangChain initialization failed: {e}")
    LANGCHAIN_AVAILABLE = False
    llm = None
    api_agent_executor = None

app = FastAPI()

# --- Request Body ---
class APIRequest(BaseModel):
    query: str

@app.get("/health")
async def health_check():
    return {"status": "healthy", "service": "api_interaction_service"}

# --- API Endpoint ---
@app.post("/interact")
async def interact_with_api(request: APIRequest):
    if RABBITMQ_AVAILABLE and rabbitmq_manager:
        try:
            logger.info("Using RabbitMQ for asynchronous processing")
            # Submit task to RabbitMQ
            request_id = rabbitmq_manager.send_request(request.query)
            logger.info(f"Submitted request to RabbitMQ with ID: {request_id}")
            
            # Wait for task completion (120 second timeout)
            response_data = rabbitmq_manager.get_response(request_id, timeout=120)
            logger.info(f"Received response from RabbitMQ for request ID: {request_id}")
            
            # Error handling
            if isinstance(response_data, dict) and response_data.get("error"):
                error_msg = response_data.get("message", "Unknown error")
                logger.error(f"API interaction error: {error_msg}")
                raise HTTPException(status_code=500, detail=f"API interaction error: {error_msg}")
            
            # Return result
            answer = response_data.get("answer", "No answer provided")
            logger.info(f"Returning result for request ID: {request_id}")
            return {"answer": answer}
            
        except Exception as e:
            logger.error(f"RabbitMQ task error: {e}", exc_info=True)
            raise HTTPException(status_code=500, detail=f"Processing error: {str(e)}")
    elif LANGCHAIN_AVAILABLE and api_agent_executor:
        # Fallback synchronous processing (if RabbitMQ is not available but LangChain is)
        try:
            logger.warning("RabbitMQ not available, using fallback synchronous processing")
            
            if not api_agent_executor:
                raise HTTPException(status_code=500, detail="API Agent not initialized. Check OpenAPI spec loading.")
            
            try:
                response = api_agent_executor.invoke({"input": request.query})
                answer = response.get("output")
            except Exception as e:
                logger.error(f"API interaction failed: {e}")
                raise HTTPException(status_code=500, detail=f"API interaction failed: {str(e)}")
            
            logger.info("API interaction completed successfully (fallback mode)")
            return {"answer": answer}
        except Exception as e:
            logger.error(f"Synchronous processing error: {e}", exc_info=True)
            raise HTTPException(status_code=500, detail=str(e))
    else:
        # Complete fallback if neither RabbitMQ nor LangChain is available
        logger.error("Neither RabbitMQ nor LangChain components are available")
        raise HTTPException(status_code=500, detail="Service unavailable")

# WebSocket endpoint for streaming API interaction
@app.websocket("/interact-stream")
async def interact_with_api_stream(websocket: WebSocket):
    """Handle WebSocket requests for streaming API interaction"""
    await websocket.accept()
    logger.info("WebSocket connection established for streaming API interaction")
    
    try:
        while True:
            # Receive data from client
            data = await websocket.receive_text()
            logger.info(f"Received data for API interaction")
            
            # Parse the request
            try:
                request_data = json.loads(data)
                query = request_data.get("query", "")
                
                if not query:
                    await websocket.send_text("Error: Query must be provided")
                    continue
            except json.JSONDecodeError:
                await websocket.send_text("Error: Invalid JSON format")
                continue
            
            if RABBITMQ_AVAILABLE and rabbitmq_manager:
                try:
                    logger.info("Using RabbitMQ for asynchronous processing via WebSocket")
                    # Submit task to RabbitMQ
                    request_id = rabbitmq_manager.send_request(query)
                    logger.info(f"Submitted request to RabbitMQ with ID: {request_id}")
                    
                    # Send initial processing message
                    await websocket.send_text("Processing...")
                    
                    # Wait for task completion (180 second timeout for longer API interactions)
                    response_data = rabbitmq_manager.get_response(request_id, timeout=180)
                    logger.info(f"Received response from RabbitMQ for request ID: {request_id}")
                    
                    # Error handling
                    if isinstance(response_data, dict) and response_data.get("error"):
                        error_msg = response_data.get("message", "Unknown error")
                        await websocket.send_text(f"Error: {error_msg}")
                        continue
                    
                    # Send result
                    answer = response_data.get("answer", "No answer provided")
                    logger.info(f"Sending result for request ID: {request_id}")
                    await websocket.send_text(answer)
                    
                except Exception as e:
                    logger.error(f"RabbitMQ task error in WebSocket: {e}", exc_info=True)
                    await websocket.send_text(f"Processing error: {str(e)}")
            elif LANGCHAIN_AVAILABLE and api_agent_executor:
                # Fallback synchronous processing (if RabbitMQ is not available but LangChain is)
                try:
                    logger.warning("RabbitMQ not available, using fallback synchronous processing in WebSocket")
                    
                    # Send initial processing message
                    await websocket.send_text("Processing...")
                    
                    if not api_agent_executor:
                        await websocket.send_text("Error: API Agent not initialized. Check OpenAPI spec loading.")
                        continue
                    
                    try:
                        response = api_agent_executor.invoke({"input": query})
                        answer = response.get("output")
                    except Exception as e:
                        logger.error(f"API interaction failed: {e}")
                        await websocket.send_text(f"Error: API interaction failed: {str(e)}")
                        continue
                    
                    logger.info("API interaction completed successfully (fallback mode in WebSocket)")
                    await websocket.send_text(answer)
                except Exception as e:
                    logger.error(f"Synchronous processing error in WebSocket: {e}", exc_info=True)
                    await websocket.send_text(f"Error: {str(e)}")
            else:
                # Complete fallback if neither RabbitMQ nor LangChain is available
                logger.error("Neither RabbitMQ nor LangChain components are available")
                await websocket.send_text("Error: Service unavailable")
                    
    except WebSocketDisconnect:
        logger.info("WebSocket connection closed")
    except Exception as e:
        logger.error(f"WebSocket error: {e}", exc_info=True)
        await websocket.send_text(f"System error: {str(e)}")

if __name__ == "__main__":
    import uvicorn
    logger.info("Starting service on 0.0.0.0:8007")
    uvicorn.run(app, host="0.0.0.0", port=8007)