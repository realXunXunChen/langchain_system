import logging
import os
import sys
import asyncio
import json

# Get the directory of the current script
current_dir = os.path.dirname(os.path.abspath(__file__))

# Configure logging - save logs to the current directory
log_file_path = os.path.join(current_dir, 'extraction_service.log')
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

logger = logging.getLogger("extraction_service")
logger.info("Initializing Extraction service...")
logger.info(f"Log file location: {log_file_path}")

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from pydantic import BaseModel, Field
from typing import List, Optional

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

# Import LLM client (for fallback)
try:
    sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    from llm_client import get_completion
    
    # --- Pydantic Schemas for Extraction ---
    class Person(BaseModel):
        name: str = Field(description="The name of the person")
        age: Optional[int] = Field(description="The age of the person")

    class Information(BaseModel):
        people: List[Person] = Field(description="A list of people mentioned in the text")
    
    LLM_CLIENT_AVAILABLE = True
    logger.info("LLM client is available")
except Exception as e:
    logger.warning(f"LLM client import failed: {e}")
    LLM_CLIENT_AVAILABLE = False
    get_completion = None

app = FastAPI()

# --- Request Body ---
class ExtractionRequest(BaseModel):
    text: str

@app.get("/health")
async def health_check():
    return {"status": "healthy", "service": "extraction_service"}

# --- API Endpoint ---
@app.post("/extract")
async def extract_info(request: ExtractionRequest):
    if RABBITMQ_AVAILABLE and rabbitmq_manager:
        try:
            logger.info("Using RabbitMQ for asynchronous processing")
            # Submit task to RabbitMQ
            request_id = rabbitmq_manager.send_request(request.text)
            logger.info(f"Submitted request to RabbitMQ with ID: {request_id}")
            
            # Wait for task completion (60 second timeout)
            response_data = rabbitmq_manager.get_response(request_id, timeout=60)
            logger.info(f"Received response from RabbitMQ for request ID: {request_id}")
            
            # Error handling
            if isinstance(response_data, dict) and response_data.get("error"):
                error_msg = response_data.get("message", "Unknown error")
                logger.error(f"Extraction error: {error_msg}")
                raise HTTPException(status_code=500, detail=f"Extraction error: {error_msg}")
            
            # Return result
            extracted_data = response_data.get("extracted_data", "No data extracted")
            logger.info(f"Returning result for request ID: {request_id}")
            return {"extracted_data": extracted_data}
            
        except Exception as e:
            logger.error(f"RabbitMQ task error: {e}", exc_info=True)
            raise HTTPException(status_code=500, detail=f"Processing error: {str(e)}")
    elif LLM_CLIENT_AVAILABLE and get_completion:
        # Fallback synchronous processing (if RabbitMQ is not available but LLM client is)
        try:
            logger.warning("RabbitMQ not available, using fallback synchronous processing")
            
            # Manually construct the prompt for extraction
            schema = Information.model_json_schema()
            prompt = f"""
            Please extract the information from the following text based on the provided JSON schema.
            Respond with ONLY the JSON object that matches the schema, without any additional text or explanations.

            TEXT:
            {request.text}

            JSON SCHEMA:
            {json.dumps(schema, indent=2)}
            """
            
            messages = [{"role": "user", "content": prompt}]
            
            # Get completion from LLM
            response = get_completion("ms-qwen-coder", messages)
            raw_response_content = response.choices[0].message.content

            # Clean and parse the JSON response
            # Models sometimes wrap the JSON in ```json ... ```, so we clean that up.
            if raw_response_content.strip().startswith("```json"):
                cleaned_json = raw_response_content.strip().replace("```json", "").replace("```", "")
            else:
                cleaned_json = raw_response_content

            extracted_data = json.loads(cleaned_json)
            
            logger.info("Extraction completed successfully (fallback mode)")
            return {"extracted_data": extracted_data}
        except Exception as e:
            logger.error(f"Synchronous processing error: {e}", exc_info=True)
            raise HTTPException(status_code=500, detail=str(e))
    else:
        # Complete fallback if neither RabbitMQ nor LLM client is available
        logger.error("Neither RabbitMQ nor LLM client components are available")
        raise HTTPException(status_code=500, detail="Service unavailable")

# WebSocket endpoint for streaming extraction
@app.websocket("/extract-stream")
async def extract_info_stream(websocket: WebSocket):
    """Handle WebSocket requests for streaming extraction"""
    await websocket.accept()
    logger.info("WebSocket connection established for streaming extraction")
    
    try:
        while True:
            # Receive data from client
            data = await websocket.receive_text()
            logger.info(f"Received data for extraction (length: {len(data)})")
            
            # Parse the request
            try:
                request_data = json.loads(data)
                text = request_data.get("text", "")
                
                if not text:
                    await websocket.send_text("Error: Text must be provided")
                    continue
            except json.JSONDecodeError:
                # If not JSON, treat the entire message as text
                text = data
            
            if RABBITMQ_AVAILABLE and rabbitmq_manager:
                try:
                    logger.info("Using RabbitMQ for asynchronous processing via WebSocket")
                    # Submit task to RabbitMQ
                    request_id = rabbitmq_manager.send_request(text)
                    logger.info(f"Submitted request to RabbitMQ with ID: {request_id}")
                    
                    # Send initial processing message
                    await websocket.send_text("Processing...")
                    
                    # Wait for task completion (120 second timeout for longer extractions)
                    response_data = rabbitmq_manager.get_response(request_id, timeout=120)
                    logger.info(f"Received response from RabbitMQ for request ID: {request_id}")
                    
                    # Error handling
                    if isinstance(response_data, dict) and response_data.get("error"):
                        error_msg = response_data.get("message", "Unknown error")
                        await websocket.send_text(f"Error: {error_msg}")
                        continue
                    
                    # Send result
                    extracted_data = response_data.get("extracted_data", "No data extracted")
                    logger.info(f"Sending result for request ID: {request_id}")
                    await websocket.send_text(json.dumps(extracted_data))
                    
                except Exception as e:
                    logger.error(f"RabbitMQ task error in WebSocket: {e}", exc_info=True)
                    await websocket.send_text(f"Processing error: {str(e)}")
            elif LLM_CLIENT_AVAILABLE and get_completion:
                # Fallback synchronous processing (if RabbitMQ is not available but LLM client is)
                try:
                    logger.warning("RabbitMQ not available, using fallback synchronous processing in WebSocket")
                    
                    # Send initial processing message
                    await websocket.send_text("Processing...")
                    
                    # Manually construct the prompt for extraction
                    schema = Information.model_json_schema()
                    prompt = f"""
                    Please extract the information from the following text based on the provided JSON schema.
                    Respond with ONLY the JSON object that matches the schema, without any additional text or explanations.

                    TEXT:
                    {text}

                    JSON SCHEMA:
                    {json.dumps(schema, indent=2)}
                    """
                    
                    messages = [{"role": "user", "content": prompt}]
                    
                    # Get completion from LLM
                    response = get_completion("ms-qwen-coder", messages)
                    raw_response_content = response.choices[0].message.content

                    # Clean and parse the JSON response
                    # Models sometimes wrap the JSON in ```json ... ```, so we clean that up.
                    if raw_response_content.strip().startswith("```json"):
                        cleaned_json = raw_response_content.strip().replace("```json", "").replace("```", "")
                    else:
                        cleaned_json = raw_response_content

                    extracted_data = json.loads(cleaned_json)
                    
                    logger.info("Extraction completed successfully (fallback mode in WebSocket)")
                    await websocket.send_text(json.dumps(extracted_data))
                except Exception as e:
                    logger.error(f"Synchronous processing error in WebSocket: {e}", exc_info=True)
                    await websocket.send_text(f"Error: {str(e)}")
            else:
                # Complete fallback if neither RabbitMQ nor LLM client is available
                logger.error("Neither RabbitMQ nor LLM client components are available")
                await websocket.send_text("Error: Service unavailable")
                    
    except WebSocketDisconnect:
        logger.info("WebSocket connection closed")
    except Exception as e:
        logger.error(f"WebSocket error: {e}", exc_info=True)
        await websocket.send_text(f"System error: {str(e)}")

if __name__ == "__main__":
    import uvicorn
    logger.info("Starting service on 0.0.0.0:8003")
    uvicorn.run(app, host="0.0.0.0", port=8003)