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
log_file_path = os.path.join(current_dir, 'agents_service.log')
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

logger = logging.getLogger("agents_service")
logger.info("Initializing Agents service...")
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
    from langchain_openai import ChatOpenAI
    from langchain.tools import tool
    from langchain.memory import ConversationBufferMemory
    
    # --- LLM Wrapper for LangChain ---
    llm = ChatOpenAI(
        model_name="ms-qwen-coder",
        openai_api_key="sk-yA0kvtU5_bx34Eyr-B_4Xg",  # Virtual key
        openai_api_base="http://localhost:4000/v1",  # Points to our proxy
        temperature=0
    )
    
    # --- Memory Management ---
    # Global memory store for conversation history (in production, use a proper database)
    conversation_memories = {}
    
    # --- Define Tools (Wrapping our existing services) ---
    @tool
    def summarize_text(text: str) -> str:
        """Summarize a given text. Input should be the text to summarize."""
        try:
            logger.info(f"Calling summarize_text with text: {text[:100]}...")
            response = requests.post("http://localhost:8001/summarize", json={"text": text})
            response.raise_for_status()
            return response.json()["summary"]
        except Exception as e:
            logger.error(f"Error summarizing text: {e}")
            return f"Error summarizing text: {e}"
    
    @tool
    def query_document_rag(question: str) -> str:
        """Answer questions based on uploaded documents. Input should be the question to ask."""
        try:
            logger.info(f"Calling query_document_rag with question: {question}")
            response = requests.post("http://localhost:8002/query", json={"question": question})
            response.raise_for_status()
            return response.json()["answer"]
        except Exception as e:
            logger.error(f"Error querying document: {e}")
            return f"Error querying document: {e}"
    
    @tool
    def extract_information(text: str) -> str:
        """Extract structured information (like names and ages) from text. Input should be the text to extract from."""
        try:
            logger.info(f"Calling extract_information with text: {text[:100]}...")
            # Note: This tool assumes a predefined schema in the extraction service.
            # For a more general agent, the schema would also need to be passed.
            response = requests.post("http://localhost:8003/extract", json={"text": text})
            response.raise_for_status()
            return json.dumps(response.json()["extracted_data"])
        except Exception as e:
            logger.error(f"Error extracting information: {e}")
            return f"Error extracting information: {e}"
    
    @tool
    def evaluate_faithfulness(context: str, prediction: str, question: str) -> str:
        """Evaluate if a prediction is faithful to a given context. Returns a score and reasoning."""
        try:
            logger.info(f"Calling evaluate_faithfulness with question: {question[:100]}...")
            response = requests.post("http://localhost:8004/evaluate/faithfulness", json={
                "context": context,
                "prediction": prediction,
                "question": question
            })
            response.raise_for_status()
            return json.dumps(response.json()["evaluation_result"])
        except Exception as e:
            logger.error(f"Error evaluating faithfulness: {e}")
            return f"Error evaluating faithfulness: {e}"
    
    @tool
    def query_database_sql(question: str) -> str:
        """Answer questions by querying a database using SQL. Input should be the natural language question."""
        try:
            logger.info(f"Calling query_database_sql with question: {question}")
            response = requests.post("http://localhost:8005/query", json={"question": question})
            response.raise_for_status()
            return response.json()["answer"]
        except Exception as e:
            logger.error(f"Error querying database: {e}")
            return f"Error querying database: {e}"
    
    @tool
    def analyze_code(code: str, question: str) -> str:
        """Analyze a code snippet and answer questions about it. Input should be the code and the question."""
        try:
            logger.info(f"Calling analyze_code with question: {question[:100]}...")
            response = requests.post("http://localhost:8006/analyze", json={
                "code": code,
                "question": question
            })
            response.raise_for_status()
            return response.json()["answer"]
        except Exception as e:
            logger.error(f"Error analyzing code: {e}")
            return f"Error analyzing code: {e}"
    
    @tool
    def interact_with_external_api(query: str) -> str:
        """Interact with external APIs (like weather APIs). Input should be the natural language query for the API."""
        try:
            logger.info(f"Calling interact_with_external_api with query: {query}")
            response = requests.post("http://localhost:8007/interact", json={"query": query})
            response.raise_for_status()
            return response.json()["answer"]
        except Exception as e:
            logger.error(f"Error interacting with API: {e}")
            return f"Error interacting with API: {e}"
    
    # --- Agent Setup ---
    # All tools available to the agent
    agent_tools = [
        summarize_text,
        query_document_rag,
        extract_information,
        evaluate_faithfulness,
        query_database_sql,
        analyze_code,
        interact_with_external_api
    ]
    
    prompt = ChatPromptTemplate.from_messages([
        ("system", "You are a helpful AI assistant with access to various tools. Use them to answer questions and complete tasks. If you need to use multiple tools, you can call them sequentially. Be sure to provide clear and complete responses."),
        ("user", "{input}"),
        ("placeholder", "{agent_scratchpad}"),
    ])
    
    agent = create_openai_tools_agent(llm, agent_tools, prompt)
    agent_executor = AgentExecutor(agent=agent, tools=agent_tools, verbose=True, handle_parsing_errors=True)
    
    LANGCHAIN_AVAILABLE = True
    logger.info("LangChain components initialized successfully")
except Exception as e:
    logger.warning(f"LangChain initialization failed: {e}")
    LANGCHAIN_AVAILABLE = False
    llm = None
    agent_executor = None

app = FastAPI()

# --- Request Body ---
class AgentRequest(BaseModel):
    query: str
    session_id: str = "default"  # To maintain conversation history

@app.get("/health")
async def health_check():
    return {"status": "healthy", "service": "agents_service"}

# --- API Endpoint ---
@app.post("/agent_execute")
async def agent_execute(request: AgentRequest):
    if RABBITMQ_AVAILABLE and rabbitmq_manager:
        try:
            logger.info("Using RabbitMQ for asynchronous processing")
            # Submit task to RabbitMQ
            request_id = rabbitmq_manager.send_request(request.query, request.session_id)
            logger.info(f"Submitted request to RabbitMQ with ID: {request_id}")
            
            # Wait for task completion (120 second timeout)
            response_data = rabbitmq_manager.get_response(request_id, timeout=120)
            logger.info(f"Received response from RabbitMQ for request ID: {request_id}")
            
            # Error handling
            if isinstance(response_data, dict) and response_data.get("error"):
                error_msg = response_data.get("message", "Unknown error")
                logger.error(f"Agent execution error: {error_msg}")
                raise HTTPException(status_code=500, detail=f"Agent execution error: {error_msg}")
            
            # Return result
            answer = response_data.get("answer", "No answer provided")
            session_id = response_data.get("session_id", "default")
            logger.info(f"Returning result for request ID: {request_id}")
            return {"answer": answer, "session_id": session_id}
            
        except Exception as e:
            logger.error(f"RabbitMQ task error: {e}", exc_info=True)
            raise HTTPException(status_code=500, detail=f"Processing error: {str(e)}")
    elif LANGCHAIN_AVAILABLE and agent_executor:
        # Fallback synchronous processing (if RabbitMQ is not available but LangChain is)
        try:
            logger.warning("RabbitMQ not available, using fallback synchronous processing")
            
            # Get or create memory for this session
            if request.session_id not in conversation_memories:
                conversation_memories[request.session_id] = ConversationBufferMemory(memory_key="chat_history", return_messages=True)
            
            memory = conversation_memories[request.session_id]
            
            # Add user query to memory
            memory.chat_memory.add_user_message(request.query)
            
            # Execute agent with memory
            response = agent_executor.invoke({"input": request.query, "chat_history": memory.chat_memory.messages})
            answer = response.get("output", "No answer provided")
            
            # Add AI response to memory
            memory.chat_memory.add_ai_message(answer)
            
            logger.info("Agent execution completed successfully (fallback mode)")
            return {"answer": answer, "session_id": request.session_id}
        except Exception as e:
            logger.error(f"Synchronous processing error: {e}", exc_info=True)
            raise HTTPException(status_code=500, detail=str(e))
    else:
        # Complete fallback if neither RabbitMQ nor LangChain is available
        logger.error("Neither RabbitMQ nor LangChain components are available")
        raise HTTPException(status_code=500, detail="Service unavailable")

# WebSocket endpoint for streaming agent execution
@app.websocket("/agent_execute_stream")
async def agent_execute_stream(websocket: WebSocket):
    """Handle WebSocket requests for streaming agent execution"""
    await websocket.accept()
    logger.info("WebSocket connection established for streaming agent execution")
    
    try:
        while True:
            # Receive data from client
            data = await websocket.receive_text()
            logger.info(f"Received data for agent execution")
            
            # Parse the request
            try:
                request_data = json.loads(data)
                query = request_data.get("query", "")
                session_id = request_data.get("session_id", "default")
                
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
                    request_id = rabbitmq_manager.send_request(query, session_id)
                    logger.info(f"Submitted request to RabbitMQ with ID: {request_id}")
                    
                    # Send initial processing message
                    await websocket.send_text("Processing...")
                    
                    # Wait for task completion (180 second timeout for longer executions)
                    response_data = rabbitmq_manager.get_response(request_id, timeout=180)
                    logger.info(f"Received response from RabbitMQ for request ID: {request_id}")
                    
                    # Error handling
                    if isinstance(response_data, dict) and response_data.get("error"):
                        error_msg = response_data.get("message", "Unknown error")
                        await websocket.send_text(f"Error: {error_msg}")
                        continue
                    
                    # Send result
                    answer = response_data.get("answer", "No answer provided")
                    session_id = response_data.get("session_id", "default")
                    result = {"answer": answer, "session_id": session_id}
                    logger.info(f"Sending result for request ID: {request_id}")
                    await websocket.send_text(json.dumps(result))
                    
                except Exception as e:
                    logger.error(f"RabbitMQ task error in WebSocket: {e}", exc_info=True)
                    await websocket.send_text(f"Processing error: {str(e)}")
            elif LANGCHAIN_AVAILABLE and agent_executor:
                # Fallback synchronous processing (if RabbitMQ is not available but LangChain is)
                try:
                    logger.warning("RabbitMQ not available, using fallback synchronous processing in WebSocket")
                    
                    # Send initial processing message
                    await websocket.send_text("Processing...")
                    
                    # Get or create memory for this session
                    if session_id not in conversation_memories:
                        conversation_memories[session_id] = ConversationBufferMemory(memory_key="chat_history", return_messages=True)
                    
                    memory = conversation_memories[session_id]
                    
                    # Add user query to memory
                    memory.chat_memory.add_user_message(query)
                    
                    # Execute agent with memory
                    response = agent_executor.invoke({"input": query, "chat_history": memory.chat_memory.messages})
                    answer = response.get("output", "No answer provided")
                    
                    # Add AI response to memory
                    memory.chat_memory.add_ai_message(answer)
                    
                    result = {"answer": answer, "session_id": session_id}
                    logger.info("Agent execution completed successfully (fallback mode in WebSocket)")
                    await websocket.send_text(json.dumps(result))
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

@app.post("/clear_memory")
async def clear_memory(session_id: str = "default"):
    """Clear conversation memory for a session"""
    if session_id in conversation_memories:
        del conversation_memories[session_id]
    return {"message": f"Memory cleared for session {session_id}"}

if __name__ == "__main__":
    import uvicorn
    logger.info("Starting service on 0.0.0.0:8009")
    uvicorn.run(app, host="0.0.0.0", port=8009)