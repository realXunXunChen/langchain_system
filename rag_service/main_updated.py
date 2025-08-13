import logging
import os
import sys
import asyncio
import json
import time

# Get the directory of the current script
current_dir = os.path.dirname(os.path.abspath(__file__))

# Configure logging - save logs to the current directory
log_file_path = os.path.join(current_dir, 'rag_service.log')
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

logger = logging.getLogger("rag_service")
logger.info("Initializing RAG service...")
logger.info(f"Log file location: {log_file_path}")

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect, UploadFile, File, Form
from pydantic import BaseModel
import sys
import os

# Add the parent directory to the path to allow imports
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Import shared logging
from ..shared_logging import setup_logger, log_request_response, log_error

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
    LLM_CLIENT_AVAILABLE = True
    logger.info("LLM client is available")
except Exception as e:
    logger.warning(f"LLM client import failed: {e}")
    LLM_CLIENT_AVAILABLE = False
    get_completion = None

app = FastAPI()

# --- Request Body ---
class QueryRequest(BaseModel):
    question: str

@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {"status": "healthy", "service": "rag_service"}

# --- API Endpoint ---
@app.post("/query")
async def query_document(request: QueryRequest):
    if RABBITMQ_AVAILABLE and rabbitmq_manager:
        try:
            logger.info("Using RabbitMQ for asynchronous processing")
            # Submit task to RabbitMQ
            request_id = rabbitmq_manager.send_request(request.question)
            logger.info(f"Submitted request to RabbitMQ with ID: {request_id}")
            
            # Wait for task completion (120 second timeout for longer queries)
            response_data = rabbitmq_manager.get_response(request_id, timeout=120)
            logger.info(f"Received response from RabbitMQ for request ID: {request_id}")
            
            # Error handling
            if isinstance(response_data, dict) and response_data.get("error"):
                error_msg = response_data.get("message", "Unknown error")
                logger.error(f"RAG query error: {error_msg}")
                raise HTTPException(status_code=500, detail=f"RAG query error: {error_msg}")
            
            # Return result
            answer = response_data.get("answer", "No answer generated")
            source_documents = response_data.get("source_documents", [])
            logger.info(f"Returning result for request ID: {request_id}")
            return {"answer": answer, "source_documents": source_documents}
            
        except Exception as e:
            logger.error(f"RabbitMQ task error: {e}", exc_info=True)
            raise HTTPException(status_code=500, detail=f"Processing error: {str(e)}")
    elif LLM_CLIENT_AVAILABLE and get_completion:
        # Fallback synchronous processing (if RabbitMQ is not available but LLM client is)
        try:
            logger.warning("RabbitMQ not available, using fallback synchronous processing")
            
            # NOTE: This is a simplified fallback that doesn't actually implement the full RAG pipeline
            # In a real implementation, you would need to implement the full RAG logic here
            
            # Build a simple prompt for fallback
            prompt = f"请根据你的知识回答以下问题：{request.question}"
            
            messages = [{"role": "user", "content": prompt}]
            
            # Get completion from LLM
            response = get_completion("ms-qwen-coder", messages)
            answer = response.choices[0].message.content
            
            logger.info("RAG query completed successfully (fallback mode)")
            return {"answer": answer, "source_documents": []}
        except Exception as e:
            logger.error(f"Synchronous processing error: {e}", exc_info=True)
            raise HTTPException(status_code=500, detail=str(e))
    else:
        # Complete fallback if neither RabbitMQ nor LLM client is available
        logger.error("Neither RabbitMQ nor LLM client components are available")
        raise HTTPException(status_code=500, detail="Service unavailable")

# WebSocket endpoint for streaming RAG queries
@app.websocket("/query-stream")
async def query_document_stream(websocket: WebSocket):
    """Handle WebSocket requests for streaming RAG queries"""
    await websocket.accept()
    logger.info("WebSocket connection established for streaming RAG queries")
    
    try:
        while True:
            # Receive data from client
            data = await websocket.receive_text()
            logger.info(f"Received data for RAG query (length: {len(data)})")
            
            # Parse the request
            try:
                request_data = json.loads(data)
                question = request_data.get("question", "")
                
                if not question:
                    await websocket.send_text("Error: Question must be provided")
                    continue
            except json.JSONDecodeError:
                # If not JSON, treat the entire message as the question
                question = data
            
            if RABBITMQ_AVAILABLE and rabbitmq_manager:
                try:
                    logger.info("Using RabbitMQ for asynchronous processing via WebSocket")
                    # Submit task to RabbitMQ
                    request_id = rabbitmq_manager.send_request(question)
                    logger.info(f"Submitted request to RabbitMQ with ID: {request_id}")
                    
                    # Send initial processing message
                    await websocket.send_text("Processing...")
                    
                    # Wait for task completion (180 second timeout for longer queries)
                    response_data = rabbitmq_manager.get_response(request_id, timeout=180)
                    logger.info(f"Received response from RabbitMQ for request ID: {request_id}")
                    
                    # Error handling
                    if isinstance(response_data, dict) and response_data.get("error"):
                        error_msg = response_data.get("message", "Unknown error")
                        await websocket.send_text(f"Error: {error_msg}")
                        continue
                    
                    # Send result
                    answer = response_data.get("answer", "No answer generated")
                    source_documents = response_data.get("source_documents", [])
                    result = {"answer": answer, "source_documents": source_documents}
                    logger.info(f"Sending result for request ID: {request_id}")
                    await websocket.send_text(json.dumps(result))
                    
                except Exception as e:
                    logger.error(f"RabbitMQ task error in WebSocket: {e}", exc_info=True)
                    await websocket.send_text(f"Processing error: {str(e)}")
            elif LLM_CLIENT_AVAILABLE and get_completion:
                # Fallback synchronous processing (if RabbitMQ is not available but LLM client is)
                try:
                    logger.warning("RabbitMQ not available, using fallback synchronous processing in WebSocket")
                    
                    # Send initial processing message
                    await websocket.send_text("Processing...")
                    
                    # Build a simple prompt for fallback
                    prompt = f"请根据你的知识回答以下问题：{question}"
                    
                    messages = [{"role": "user", "content": prompt}]
                    
                    # Get completion from LLM
                    response = get_completion("ms-qwen-coder", messages)
                    answer = response.choices[0].message.content
                    
                    result = {"answer": answer, "source_documents": []}
                    logger.info("RAG query completed successfully (fallback mode in WebSocket)")
                    await websocket.send_text(json.dumps(result))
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

# Document upload endpoint (simplified for this example)
@app.post("/upload")
async def upload_document(file: UploadFile = File(...)):
    """Simplified document upload endpoint"""
    try:
        logger.info(f"Starting document upload: {file.filename}")
        
        # In a real implementation, you would process the uploaded document
        # For this example, we'll just acknowledge the upload
        
        return {"message": f"Document '{file.filename}' upload started.", "task_id": "dummy_task_id"}
    except Exception as e:
        logger.error(f"Document upload failed: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))

if __name__ == "__main__":
    import uvicorn
    logger.info("Starting service on 0.0.0.0:8002")
    uvicorn.run(app, host="0.0.0.0", port=8002)