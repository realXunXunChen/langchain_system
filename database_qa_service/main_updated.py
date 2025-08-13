import logging
import os
import sys
import asyncio
import json
import re

# Get the directory of the current script
current_dir = os.path.dirname(os.path.abspath(__file__))

# Configure logging - save logs to the current directory
log_file_path = os.path.join(current_dir, 'database_qa_service.log')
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

logger = logging.getLogger("database_qa_service")
logger.info("Initializing Database QA service...")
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

# Import LangChain components (for fallback)
try:
    from langchain_community.utilities import SQLDatabase
    from langchain_core.prompts import PromptTemplate
    from langchain_core.runnables import RunnablePassthrough
    from langchain_core.output_parsers import StrOutputParser
    from langchain_openai import ChatOpenAI
    
    # --- Database Connection ---
    DB_PATH = "G:/Application/my_script/work/qwen_code/langchain_system/sample.db"
    db = SQLDatabase.from_uri(f"sqlite:///{DB_PATH}")
    
    # --- LLM Wrapper for LangChain ---
    llm = ChatOpenAI(
        model_name="ms-qwen-coder",
        openai_api_key="sk-yA0kvtU5_bx34Eyr-B_4Xg",  # Virtual key
        openai_api_base="http://localhost:4000/v1",  # Points to our proxy
        temperature=0  # SQL generation should be deterministic
    )
    
    # --- Prompt Template for SQL Generation ---
    sql_prompt_template = """Given the table schema below, write a SQL query that answers the user's question. **Respond with ONLY the SQL query and nothing else.**

Schema: {schema}

Question: {question}
"""
    
    PROMPT = PromptTemplate.from_template(sql_prompt_template)
    
    # --- Chains and Parsers ---
    def extract_sql_from_response(text: str) -> str:
        """Extracts the SQL query from the model's response, handling markdown code blocks."""
        match = re.search(r"```(?:sql)?\n(.*?)```", text, re.DOTALL)
        if match:
            return match.group(1).strip()
        return text.strip()
    
    # 1. SQL Generation Chain
    sql_chain = (
        RunnablePassthrough.assign(schema=lambda x: db.get_table_info())
        | PROMPT
        | llm
        | StrOutputParser()
        | extract_sql_from_response
    )
    
    # 2. Full Query-to-Answer Chain
    qa_chain = (
        RunnablePassthrough.assign(query=sql_chain).assign(
            result=lambda x: db.run(x["query"])
        )
    )
    
    LANGCHAIN_AVAILABLE = True
    logger.info("LangChain components initialized successfully")
except Exception as e:
    logger.warning(f"LangChain initialization failed: {e}")
    LANGCHAIN_AVAILABLE = False
    db = None
    llm = None
    PROMPT = None
    sql_chain = None
    qa_chain = None

app = FastAPI()

# --- Request Body ---
class QueryRequest(BaseModel):
    question: str

@app.get("/health")
async def health_check():
    return {"status": "healthy", "service": "database_qa_service"}

# --- API Endpoint ---
@app.post("/query")
async def query_database(request: QueryRequest):
    if RABBITMQ_AVAILABLE and rabbitmq_manager:
        try:
            logger.info("Using RabbitMQ for asynchronous processing")
            # Submit task to RabbitMQ
            request_id = rabbitmq_manager.send_request(request.question)
            logger.info(f"Submitted request to RabbitMQ with ID: {request_id}")
            
            # Wait for task completion (60 second timeout)
            response_data = rabbitmq_manager.get_response(request_id, timeout=60)
            logger.info(f"Received response from RabbitMQ for request ID: {request_id}")
            
            # Error handling
            if isinstance(response_data, dict) and response_data.get("error"):
                error_msg = response_data.get("message", "Unknown error")
                logger.error(f"Database QA error: {error_msg}")
                raise HTTPException(status_code=500, detail=f"Database QA error: {error_msg}")
            
            # Return result
            answer = response_data.get("answer", "No answer generated")
            generated_sql = response_data.get("generated_sql", "No SQL generated")
            logger.info(f"Returning result for request ID: {request_id}")
            return {"answer": answer, "generated_sql": generated_sql}
            
        except Exception as e:
            logger.error(f"RabbitMQ task error: {e}", exc_info=True)
            raise HTTPException(status_code=500, detail=f"Processing error: {str(e)}")
    elif LANGCHAIN_AVAILABLE and qa_chain:
        # Fallback synchronous processing (if RabbitMQ is not available but LangChain is)
        try:
            logger.warning("RabbitMQ not available, using fallback synchronous processing")
            
            # Invoke the full chain
            result = qa_chain.invoke({"question": request.question})
            return {"answer": result["result"], "generated_sql": result["query"]}
        except Exception as e:
            logger.error(f"Synchronous processing error: {e}", exc_info=True)
            raise HTTPException(status_code=500, detail=str(e))
    else:
        # Complete fallback if neither RabbitMQ nor LangChain is available
        logger.error("Neither RabbitMQ nor LangChain components are available")
        raise HTTPException(status_code=500, detail="Service unavailable")

# WebSocket endpoint for streaming database QA
@app.websocket("/query-stream")
async def query_database_stream(websocket: WebSocket):
    """Handle WebSocket requests for streaming database QA"""
    await websocket.accept()
    logger.info("WebSocket connection established for streaming database QA")
    
    try:
        while True:
            # Receive data from client
            data = await websocket.receive_text()
            logger.info(f"Received data for database QA: {data}")
            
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
                    
                    # Wait for task completion (120 second timeout for longer queries)
                    response_data = rabbitmq_manager.get_response(request_id, timeout=120)
                    logger.info(f"Received response from RabbitMQ for request ID: {request_id}")
                    
                    # Error handling
                    if isinstance(response_data, dict) and response_data.get("error"):
                        error_msg = response_data.get("message", "Unknown error")
                        await websocket.send_text(f"Error: {error_msg}")
                        continue
                    
                    # Send result
                    answer = response_data.get("answer", "No answer generated")
                    generated_sql = response_data.get("generated_sql", "No SQL generated")
                    result = f"Answer: {answer}\n\nGenerated SQL: {generated_sql}"
                    logger.info(f"Sending result for request ID: {request_id}")
                    await websocket.send_text(result)
                    
                except Exception as e:
                    logger.error(f"RabbitMQ task error in WebSocket: {e}", exc_info=True)
                    await websocket.send_text(f"Processing error: {str(e)}")
            elif LANGCHAIN_AVAILABLE and qa_chain:
                # Fallback synchronous processing (if RabbitMQ is not available but LangChain is)
                try:
                    logger.warning("RabbitMQ not available, using fallback synchronous processing in WebSocket")
                    
                    # Send initial processing message
                    await websocket.send_text("Processing...")
                    
                    # Invoke the full chain
                    result = qa_chain.invoke({"question": question})
                    response_text = f"Answer: {result['result']}\n\nGenerated SQL: {result['query']}"
                    
                    logger.info("Database QA completed successfully (fallback mode in WebSocket)")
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
    logger.info("Starting service on 0.0.0.0:8005")
    uvicorn.run(app, host="0.0.0.0", port=8005)