import logging
import os
import sys
import asyncio
import json

# Get the directory of the current script
current_dir = os.path.dirname(os.path.abspath(__file__))

# Configure logging - save logs to the current directory

log_file_path = os.path.join(current_dir, 'logs','summarization_service.log')
if 'summarization_service.log' in os.listdir(os.path.join(current_dir,'logs')):
    os.remove(log_file_path)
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

logger = logging.getLogger("summarization_service")
logger.info("Initializing Summarization service...")
logger.info(f"Log file location: {log_file_path}")

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from pydantic import BaseModel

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

app = FastAPI()

class SummarizeRequest(BaseModel):
    text: str
    model_alias: str = "qwen-local"  # Updated to match chatbot service

@app.get("/health")
async def health_check():
    return {"status": "healthy", "service": "summarization_service"}

# REST API endpoint for summarization (using a different path)
@app.post("/summarize-api")
async def summarize_api(request: SummarizeRequest):
    """Handle REST API requests for text summarization"""
    if RABBITMQ_AVAILABLE and rabbitmq_manager:
        try:
            logger.info("Using RabbitMQ for asynchronous processing")
            # Submit task to RabbitMQ
            request_id = rabbitmq_manager.send_request(request.text, request.model_alias)
            logger.info(f"Submitted request to RabbitMQ with ID: {request_id}")
            
            # Wait for task completion (60 second timeout)
            response_data = rabbitmq_manager.get_response(request_id, timeout=60)
            logger.info(f"Received response from RabbitMQ for request ID: {request_id}")
            
            # Error handling
            if isinstance(response_data, dict) and response_data.get("error"):
                error_msg = response_data.get("message", "Unknown error")
                logger.error(f"Summarization error: {error_msg}")
                raise HTTPException(status_code=500, detail=f"Summarization error: {error_msg}")
            
            # Return summary result
            summary = response_data.get("summary", "No summary generated")
            logger.info(f"Returning summary for request ID: {request_id}")
            return {"summary": summary}
            
        except Exception as e:
            logger.error(f"RabbitMQ task error: {e}", exc_info=True)
            raise HTTPException(status_code=500, detail=f"Processing error: {str(e)}")
    else:
        # Fallback synchronous processing (if RabbitMQ is not available)
        try:
            logger.warning("RabbitMQ not available, using fallback synchronous processing")
            
            # Import LLM directly (similar to chatbot service)
            from langchain_openai import ChatOpenAI
            
            # Initialize LLM
            llm = ChatOpenAI(
                model_name=request.model_alias,
                openai_api_key="sk-spYyZNLKiJgI1gi4Ithu0w",
                openai_api_base="http://localhost:4000/v1",
                temperature=0.7,
                max_retries=3
            )
            
            prompt = f"请用中文总结以下文本内容：{request.text}"
            
            # Get completion from LLM
            response = llm.invoke(prompt)
            summary = response.content
            
            logger.info("Text summarization completed successfully (fallback mode)")
            return {"summary": summary}
        except Exception as e:
            logger.error(f"Synchronous processing error: {e}", exc_info=True)
            raise HTTPException(status_code=500, detail=str(e))

# WebSocket endpoint for streaming summarization (using /summarize path)
@app.websocket("/summarize")
async def summarize(websocket: WebSocket):
    """Handle WebSocket requests for streaming text summarization on /summarize path"""
    await websocket.accept()
    logger.info("WebSocket connection established for streaming summarization on /summarize")
    
    try:
        while True:
            # Receive text from client
            data = await websocket.receive_text()
            logger.info(f"Received text for summarization (length: {len(data)})")
            
            # Parse the request
            try:
                request_data = json.loads(data)
                text = request_data.get("text", "")
                model_alias = request_data.get("model_alias", "qwen-local")
                
                if not text:
                    await websocket.send_text("Error: Empty text provided")
                    continue
            except json.JSONDecodeError:
                # If not JSON, treat the entire message as text
                text = data
                model_alias = "qwen-local"
            
            if RABBITMQ_AVAILABLE and rabbitmq_manager:
                try:
                    logger.info("Using RabbitMQ for asynchronous processing via WebSocket")
                    # Submit task to RabbitMQ
                    request_id = rabbitmq_manager.send_request(text, model_alias)
                    logger.info(f"Submitted request to RabbitMQ with ID: {request_id}")
                    
                    # # Send initial processing message
                    # await websocket.send_text("Processing...")
                    
                    # Wait for task completion (120 second timeout for longer texts)
                    response_data = rabbitmq_manager.get_response(request_id, timeout=120)
                    logger.info(f"Received response from RabbitMQ for request ID: {request_id}")
                    
                    # Error handling
                    if isinstance(response_data, dict) and response_data.get("error"):
                        error_msg = response_data.get("message", "Unknown error")
                        await websocket.send_text(f"Error: {error_msg}")
                        continue
                    
                    # Send summary result
                    summary = response_data.get("summary", "No summary generated")
                    logger.info(f"Sending summary for request ID: {request_id}")
                    await websocket.send_text(summary)
                    
                except Exception as e:
                    logger.error(f"RabbitMQ task error in WebSocket: {e}", exc_info=True)
                    await websocket.send_text(f"Processing error: {str(e)}")
            else:
                # Fallback synchronous processing (if RabbitMQ is not available)
                try:
                    logger.warning("RabbitMQ not available, using fallback synchronous processing in WebSocket")
                    
                    # Send initial processing message
                    await websocket.send_text("Processing...")
                    
                    # Import LLM directly (similar to chatbot service)
                    from langchain_openai import ChatOpenAI
                    
                    # Initialize LLM
                    llm = ChatOpenAI(
                        model_name=model_alias,
                        openai_api_key="sk-spYyZNLKiJgI1gi4Ithu0w",
                        openai_api_base="http://localhost:4000/v1",
                        temperature=0.7,
                        max_retries=3
                    )
                    
                    prompt = f"请用中文总结以下文本内容：{text}"
                    
                    # Get completion from LLM
                    response = llm.invoke(prompt)
                    summary = response.content
                    
                    logger.info("Text summarization completed successfully (fallback mode in WebSocket)")
                    await websocket.send_text(summary)
                except Exception as e:
                    logger.error(f"Synchronous processing error in WebSocket: {e}", exc_info=True)
                    await websocket.send_text(f"Error: {str(e)}")
                    
    except WebSocketDisconnect:
        logger.info("WebSocket connection closed")
    except Exception as e:
        logger.error(f"WebSocket error: {e}", exc_info=True)
        await websocket.send_text(f"System error: {str(e)}")

if __name__ == "__main__":
    import uvicorn
    logger.info("Starting service on 0.0.0.0:8001")
    uvicorn.run(app, host="0.0.0.0", port=8001)