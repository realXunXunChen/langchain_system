import logging
import os
import sys
import asyncio
import json

# Get the directory of the current script
current_dir = os.path.dirname(os.path.abspath(__file__))

# Configure logging - save logs to the current directory
log_file_path = os.path.join(current_dir, 'evaluation_service.log')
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

logger = logging.getLogger("evaluation_service")
logger.info("Initializing Evaluation service...")
logger.info(f"Log file location: {log_file_path}")

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from pydantic import BaseModel, Field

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
    from langchain.evaluation import load_evaluator
    from langchain_openai import ChatOpenAI
    
    # --- LLM Wrapper for LangChain ---
    llm = ChatOpenAI(
        model_name="ms-qwen-coder",
        openai_api_key="sk-yA0kvtU5_bx34Eyr-B_4Xg",  # Virtual key
        openai_api_base="http://localhost:4000/v1"  # Points to our proxy
    )
    
    LANGCHAIN_AVAILABLE = True
    logger.info("LangChain components initialized successfully")
except Exception as e:
    logger.warning(f"LangChain initialization failed: {e}")
    LANGCHAIN_AVAILABLE = False
    llm = None

app = FastAPI()

# --- Request Body ---
class EvaluationRequest(BaseModel):
    context: str = Field(description="The source text or context.")
    prediction: str = Field(description="The AI-generated answer to be evaluated.")
    question: str = Field(description="The original question that was asked.")

@app.get("/health")
async def health_check():
    return {"status": "healthy", "service": "evaluation_service"}

# --- API Endpoint ---
@app.post("/evaluate/faithfulness")
async def evaluate_faithfulness(request: EvaluationRequest):
    if RABBITMQ_AVAILABLE and rabbitmq_manager:
        try:
            logger.info("Using RabbitMQ for asynchronous processing")
            # Submit task to RabbitMQ
            request_id = rabbitmq_manager.send_request(request.context, request.prediction, request.question)
            logger.info(f"Submitted request to RabbitMQ with ID: {request_id}")
            
            # Wait for task completion (60 second timeout)
            response_data = rabbitmq_manager.get_response(request_id, timeout=60)
            logger.info(f"Received response from RabbitMQ for request ID: {request_id}")
            
            # Error handling
            if isinstance(response_data, dict) and response_data.get("error"):
                error_msg = response_data.get("message", "Unknown error")
                logger.error(f"Evaluation error: {error_msg}")
                raise HTTPException(status_code=500, detail=f"Evaluation error: {error_msg}")
            
            # Return result
            evaluation_result = response_data.get("evaluation_result", "No result generated")
            logger.info(f"Returning result for request ID: {request_id}")
            return {"evaluation_result": evaluation_result}
            
        except Exception as e:
            logger.error(f"RabbitMQ task error: {e}", exc_info=True)
            raise HTTPException(status_code=500, detail=f"Processing error: {str(e)}")
    elif LANGCHAIN_AVAILABLE and llm:
        # Fallback synchronous processing (if RabbitMQ is not available but LangChain is)
        try:
            logger.warning("RabbitMQ not available, using fallback synchronous processing")
            
            # Define the custom criterion for faithfulness
            custom_criteria = {"faithfulness": "Is the prediction grounded in the context? Does it contain any information not present in the context?"}

            # Load the criteria evaluator with the custom criteria
            evaluator = load_evaluator("criteria", llm=llm, criteria=custom_criteria)
            
            # Run the evaluation
            result = evaluator.evaluate_strings(
                prediction=request.prediction,
                input=request.question,
                reference=request.context
            )
            
            return {"evaluation_result": result}
        except Exception as e:
            logger.error(f"Synchronous processing error: {e}", exc_info=True)
            raise HTTPException(status_code=500, detail=str(e))
    else:
        # Complete fallback if neither RabbitMQ nor LangChain is available
        logger.error("Neither RabbitMQ nor LangChain components are available")
        raise HTTPException(status_code=500, detail="Service unavailable")

# WebSocket endpoint for streaming evaluation
@app.websocket("/evaluate-stream")
async def evaluate_faithfulness_stream(websocket: WebSocket):
    """Handle WebSocket requests for streaming evaluation"""
    await websocket.accept()
    logger.info("WebSocket connection established for streaming evaluation")
    
    try:
        while True:
            # Receive data from client
            data = await websocket.receive_text()
            logger.info(f"Received data for evaluation")
            
            # Parse the request
            try:
                request_data = json.loads(data)
                context = request_data.get("context", "")
                prediction = request_data.get("prediction", "")
                question = request_data.get("question", "")
                
                if not context or not prediction or not question:
                    await websocket.send_text("Error: Context, prediction, and question must be provided")
                    continue
            except json.JSONDecodeError:
                await websocket.send_text("Error: Invalid JSON format")
                continue
            
            if RABBITMQ_AVAILABLE and rabbitmq_manager:
                try:
                    logger.info("Using RabbitMQ for asynchronous processing via WebSocket")
                    # Submit task to RabbitMQ
                    request_id = rabbitmq_manager.send_request(context, prediction, question)
                    logger.info(f"Submitted request to RabbitMQ with ID: {request_id}")
                    
                    # Send initial processing message
                    await websocket.send_text("Processing...")
                    
                    # Wait for task completion (120 second timeout for longer evaluations)
                    response_data = rabbitmq_manager.get_response(request_id, timeout=120)
                    logger.info(f"Received response from RabbitMQ for request ID: {request_id}")
                    
                    # Error handling
                    if isinstance(response_data, dict) and response_data.get("error"):
                        error_msg = response_data.get("message", "Unknown error")
                        await websocket.send_text(f"Error: {error_msg}")
                        continue
                    
                    # Send result
                    evaluation_result = response_data.get("evaluation_result", "No result generated")
                    result = json.dumps(evaluation_result)
                    logger.info(f"Sending result for request ID: {request_id}")
                    await websocket.send_text(result)
                    
                except Exception as e:
                    logger.error(f"RabbitMQ task error in WebSocket: {e}", exc_info=True)
                    await websocket.send_text(f"Processing error: {str(e)}")
            elif LANGCHAIN_AVAILABLE and llm:
                # Fallback synchronous processing (if RabbitMQ is not available but LangChain is)
                try:
                    logger.warning("RabbitMQ not available, using fallback synchronous processing in WebSocket")
                    
                    # Send initial processing message
                    await websocket.send_text("Processing...")
                    
                    # Define the custom criterion for faithfulness
                    custom_criteria = {"faithfulness": "Is the prediction grounded in the context? Does it contain any information not present in the context?"}

                    # Load the criteria evaluator with the custom criteria
                    evaluator = load_evaluator("criteria", llm=llm, criteria=custom_criteria)
                    
                    # Run the evaluation
                    result = evaluator.evaluate_strings(
                        prediction=prediction,
                        input=question,
                        reference=context
                    )
                    
                    response_text = json.dumps(result)
                    logger.info("Evaluation completed successfully (fallback mode in WebSocket)")
                    await websocket.send_text(response_text)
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
    logger.info("Starting service on 0.0.0.0:8004")
    uvicorn.run(app, host="0.0.0.0", port=8004)