import logging
import os
import sys
import asyncio
import json

# Get the directory of the current script
current_dir = os.path.dirname(os.path.abspath(__file__))

# Configure logging - save logs to the current directory
log_file_path = os.path.join(current_dir, 'code_understanding_service.log')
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

logger = logging.getLogger("code_understanding_service")
logger.info("Initializing Code Understanding service...")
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

app = FastAPI()

# --- Request Body ---
class CodeRequest(BaseModel):
    code: str = Field(description="The code snippet to analyze.")
    question: str = Field(description="The question about the code.")

@app.get("/health")
async def health_check():
    return {"status": "healthy", "service": "code_understanding_service"}

# --- API Endpoint ---
@app.post("/analyze")
async def analyze_code(request: CodeRequest):
    if RABBITMQ_AVAILABLE and rabbitmq_manager:
        try:
            logger.info("Using RabbitMQ for asynchronous processing")
            # Submit task to RabbitMQ
            request_id = rabbitmq_manager.send_request(request.code, request.question)
            logger.info(f"Submitted request to RabbitMQ with ID: {request_id}")
            
            # Wait for task completion (60 second timeout)
            response_data = rabbitmq_manager.get_response(request_id, timeout=60)
            logger.info(f"Received response from RabbitMQ for request ID: {request_id}")
            
            # Error handling
            if isinstance(response_data, dict) and response_data.get("error"):
                error_msg = response_data.get("message", "Unknown error")
                logger.error(f"Code analysis error: {error_msg}")
                raise HTTPException(status_code=500, detail=f"Analysis error: {error_msg}")
            
            # Return analysis result
            analysis_result = response_data.get("analysis_result", "No result generated")
            logger.info(f"Returning analysis result for request ID: {request_id}")
            return {"answer": analysis_result}
            
        except Exception as e:
            logger.error(f"RabbitMQ task error: {e}", exc_info=True)
            raise HTTPException(status_code=500, detail=f"Processing error: {str(e)}")
    else:
        # Fallback synchronous processing (if RabbitMQ is not available)
        try:
            logger.warning("RabbitMQ not available, using fallback synchronous processing")
            
            # Import LangChain components for fallback
            from langchain_openai import ChatOpenAI
            from langchain_core.prompts import ChatPromptTemplate
            
            # LLM Configuration
            llm = ChatOpenAI(
                model_name="ms-qwen-coder",
                openai_api_key="sk-yA0kvtU5_bx34Eyr-B_4Xg",
                openai_api_base="http://localhost:4000/v1",
                temperature=0.2,
                max_retries=3
            )
            
            # Prompt Template
            code_prompt = ChatPromptTemplate.from_messages([
                ("system", "You are an expert code analyst. Your task is to analyze code snippets and answer questions about them accurately and concisely."),
                ("human", """
                Please analyze the following code snippet and answer the question about it.
                Provide a clear and concise explanation.

                CODE:
                ```python
                {code}
                ```

                QUESTION: {question}
                
                When analyzing the code, please consider:
                1. What the code does functionally
                2. Key algorithms or patterns used
                3. Time/space complexity if relevant
                4. Potential improvements or issues
                """)
            ])
            
            # Create chain
            from langchain_core.runnables import RunnablePassthrough
            code_analysis_chain = (
                {"code": lambda x: x["code"], "question": lambda x: x["question"]}
                | code_prompt
                | llm
            )
            
            # Run the chain
            response = code_analysis_chain.invoke({
                "code": request.code,
                "question": request.question
            })
            
            answer = response.content
            logger.info("Code analysis completed successfully (fallback mode)")
            
            return {"answer": answer}
        except Exception as e:
            logger.error(f"Synchronous processing error: {e}", exc_info=True)
            raise HTTPException(status_code=500, detail=str(e))

# WebSocket endpoint for streaming code analysis
@app.websocket("/analyze-stream")
async def analyze_code_stream(websocket: WebSocket):
    """Handle WebSocket requests for streaming code analysis"""
    await websocket.accept()
    logger.info("WebSocket connection established for streaming code analysis")
    
    try:
        while True:
            # Receive data from client
            data = await websocket.receive_text()
            logger.info(f"Received data for code analysis (length: {len(data)})")
            
            # Parse the request
            try:
                request_data = json.loads(data)
                code = request_data.get("code", "")
                question = request_data.get("question", "")
                
                if not code or not question:
                    await websocket.send_text("Error: Code and question must be provided")
                    continue
            except json.JSONDecodeError:
                # If not JSON, treat the entire message as code
                code = data
                question = "Please analyze this code and explain what it does."
            
            if RABBITMQ_AVAILABLE and rabbitmq_manager:
                try:
                    logger.info("Using RabbitMQ for asynchronous processing via WebSocket")
                    # Submit task to RabbitMQ
                    request_id = rabbitmq_manager.send_request(code, question)
                    logger.info(f"Submitted request to RabbitMQ with ID: {request_id}")
                    
                    # Send initial processing message
                    await websocket.send_text("Processing...")
                    
                    # Wait for task completion (120 second timeout for longer analyses)
                    response_data = rabbitmq_manager.get_response(request_id, timeout=120)
                    logger.info(f"Received response from RabbitMQ for request ID: {request_id}")
                    
                    # Error handling
                    if isinstance(response_data, dict) and response_data.get("error"):
                        error_msg = response_data.get("message", "Unknown error")
                        await websocket.send_text(f"Error: {error_msg}")
                        continue
                    
                    # Send analysis result
                    analysis_result = response_data.get("analysis_result", "No result generated")
                    logger.info(f"Sending analysis result for request ID: {request_id}")
                    await websocket.send_text(analysis_result)
                    
                except Exception as e:
                    logger.error(f"RabbitMQ task error in WebSocket: {e}", exc_info=True)
                    await websocket.send_text(f"Processing error: {str(e)}")
            else:
                # Fallback synchronous processing (if RabbitMQ is not available)
                try:
                    logger.warning("RabbitMQ not available, using fallback synchronous processing in WebSocket")
                    
                    # Send initial processing message
                    await websocket.send_text("Processing...")
                    
                    # Import LangChain components for fallback
                    from langchain_openai import ChatOpenAI
                    from langchain_core.prompts import ChatPromptTemplate
                    
                    # LLM Configuration
                    llm = ChatOpenAI(
                        model_name="ms-qwen-coder",
                        openai_api_key="sk-yA0kvtU5_bx34Eyr-B_4Xg",
                        openai_api_base="http://localhost:4000/v1",
                        temperature=0.2,
                        max_retries=3
                    )
                    
                    # Prompt Template
                    code_prompt = ChatPromptTemplate.from_messages([
                        ("system", "You are an expert code analyst. Your task is to analyze code snippets and answer questions about them accurately and concisely."),
                        ("human", """
                        Please analyze the following code snippet and answer the question about it.
                        Provide a clear and concise explanation.

                        CODE:
                        ```python
                        {code}
                        ```

                        QUESTION: {question}
                        
                        When analyzing the code, please consider:
                        1. What the code does functionally
                        2. Key algorithms or patterns used
                        3. Time/space complexity if relevant
                        4. Potential improvements or issues
                        """)
                    ])
                    
                    # Create chain
                    from langchain_core.runnables import RunnablePassthrough
                    code_analysis_chain = (
                        {"code": lambda x: x["code"], "question": lambda x: x["question"]}
                        | code_prompt
                        | llm
                    )
                    
                    # Run the chain
                    response = code_analysis_chain.invoke({
                        "code": code,
                        "question": question
                    })
                    
                    answer = response.content
                    logger.info("Code analysis completed successfully (fallback mode in WebSocket)")
                    await websocket.send_text(answer)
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
    logger.info("Starting service on 0.0.0.0:8006")
    uvicorn.run(app, host="0.0.0.0", port=8006)