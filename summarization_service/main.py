import logging
import os
import sys
import asyncio
import json

# Configure project root and logging
project_root = r'G:\Application\my_script\work\qwen_code'
sys.path.insert(0, project_root)

log_file_path = os.path.join(project_root, 'logs', 'summarization_service.log')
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

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from pydantic import BaseModel

# Import Celery task function
CELERY_AVAILABLE = False
process_text_summarization = None

try:
    logger.info("Attempting to import Celery task function...")
    # Import the task function directly
    from langchain_system.summarization_service.tasks import process_text_summarization
    CELERY_AVAILABLE = True
    logger.info("Celery task function imported successfully")
except ImportError as e:
    logger.warning(f"Celery task function import failed: {e}")
    import traceback
    logger.warning(f"Traceback: {traceback.format_exc()}")
    CELERY_AVAILABLE = False
    process_text_summarization = None

if CELERY_AVAILABLE:
    logger.info("Celery is available")
else:
    logger.warning("Celery is NOT available, will use fallback synchronous processing")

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
    if CELERY_AVAILABLE and process_text_summarization:
        try:
            logger.info("Using Celery for asynchronous processing")
            # Submit task to Celery
            task = process_text_summarization.delay(request.text, request.model_alias)
            
            # Wait for task completion (30 second timeout)
            # Use asyncio.to_thread to avoid blocking the event loop
            result = await asyncio.wait_for(
                asyncio.to_thread(task.get),
                timeout=30.0
            )
            
            # Error handling
            if isinstance(result, dict) and result.get("error"):
                error_msg = result.get("message", "Unknown error")
                raise HTTPException(status_code=500, detail=f"Summarization error: {error_msg}")
            
            # Return summary result
            summary = result.get("summary", "No summary generated")
            return {"summary": summary}
            
        except Exception as e:
            logger.error(f"Celery task error: {e}", exc_info=True)
            raise HTTPException(status_code=500, detail=f"Processing error: {str(e)}")
    else:
        # Fallback synchronous processing (if Celery is not available)
        try:
            logger.warning("Celery not available, using fallback synchronous processing")
            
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
            
            if CELERY_AVAILABLE and process_text_summarization:
                try:
                    logger.info("Using Celery for asynchronous processing via WebSocket")
                    # Submit task to Celery
                    task = process_text_summarization.delay(text, model_alias)
                    
                    # Send initial processing message
                    await websocket.send_text("Processing...")
                    
                    # Wait for task completion (60 second timeout for longer texts)
                    # Use asyncio.to_thread to avoid blocking the event loop
                    result = await asyncio.wait_for(
                        asyncio.to_thread(task.get),
                        timeout=600.0
                    )
                    
                    # Error handling
                    if isinstance(result, dict) and result.get("error"):
                        error_msg = result.get("message", "Unknown error")
                        await websocket.send_text(f"Error: {error_msg}")
                        continue
                    
                    # Send summary result
                    summary = result.get("summary", "No summary generated")
                    await websocket.send_text(summary)
                    
                except Exception as e:
                    logger.error(f"Celery task error in WebSocket: {e}", exc_info=True)
                    await websocket.send_text(f"Processing error: {str(e)}")
            else:
                # Fallback synchronous processing (if Celery is not available)
                try:
                    logger.warning("Celery not available, using fallback synchronous processing in WebSocket")
                    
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
