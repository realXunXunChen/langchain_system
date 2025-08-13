import logging
import os
import sys
import json
import asyncio

# # import time
# import uuid
# Configure project root and logging
project_root = r'G:\Application\my_script\work\qwen_code'
sys.path.insert(0, project_root)

log_file_path = os.path.join(project_root,'langchain_system','chatbots_service','logs', 'chatbot_service.log')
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

logger = logging.getLogger("chatbot_service")
logger.info("Initializing Chatbot service...")

# Import required modules
import redis
from typing import Dict
from langchain_core.messages import HumanMessage, AIMessage
from langchain_core.runnables.history import RunnableWithMessageHistory
from langchain_core.chat_history import BaseChatMessageHistory
from langchain_community.chat_message_histories import ChatMessageHistory
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_openai import ChatOpenAI

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
# from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect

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

app = FastAPI()

# Redis Connection
redis_client = redis.Redis(
    host='101.132.123.161',
    port=6379,
    password='Cxx159144031',
    db=0,
    decode_responses=True
)

# Test Redis connection
try:
    redis_client.ping()
    logger.info("Redis connected successfully")
except redis.exceptions.ConnectionError as e:
    logger.error(f"Redis connection failed: {e}")
    sys.exit(1)

# LLM Configuration
# llm = ChatOpenAI(
#     model_name="ms-qwen-coder",
#     openai_api_key="sk-yA0kvtU5_bx34Eyr-B_4Xg",
#     openai_api_base="http://localhost:4000/v1",
#     temperature=0.7,
#     max_retries=3
# )

# llm = ChatOpenAI(
#     model_name="deepseek-online",
#     openai_api_key="sk-2SJjl2_kBwfnxFdsZa-hQg",
#     openai_api_base="http://localhost:4000/v1",
#     temperature=0.7,
#     max_retries=3
# )

llm = ChatOpenAI(
    model_name="qwen-local",
    openai_api_key="sk-spYyZNLKiJgI1gi4Ithu0w",
    openai_api_base="http://localhost:4000/v1",
    temperature=0.7,
    max_retries=3
)

# RabbitMQ Manager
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

# Message History Store
store: Dict[str, BaseChatMessageHistory] = {}

def get_session_history(session_id: str) -> BaseChatMessageHistory:
    if session_id not in store:
        history_key = f"chat_history:{session_id}"
        if redis_client.exists(history_key):
            messages_data = json.loads(redis_client.get(history_key))
            loaded_messages = [
                HumanMessage(content=msg["content"]) if msg["role"] == "user"
                else AIMessage(content=msg["content"])
                for msg in messages_data
            ]
            store[session_id] = ChatMessageHistory(messages=loaded_messages)
            logger.info(f"Loaded history for {session_id}")
        else:
            store[session_id] = ChatMessageHistory()
            logger.info(f"Created new history for {session_id}")
    return store[session_id]

# Chatbot Chain
prompt = ChatPromptTemplate.from_messages([
    ("system", "You are a helpful AI assistant."),
    MessagesPlaceholder(variable_name="history"),
    ("human", "{input}"),
])

chain = prompt | llm

with_message_history = RunnableWithMessageHistory(
    chain,
    get_session_history,
    input_messages_key="input",
    history_messages_key="history",
)

@app.get("/health")
async def health_check():
    return {"status": "healthy", "service": "chatbot_service"}

# 简化WebSocket处理 - 专注于任务分发
@app.websocket("/chat")
async def websocket_endpoint(websocket: WebSocket, client_id: str):
    await websocket.accept()
    logger.info(f"Client {client_id} connected")
    
    try:
        while True:
            user_message = await websocket.receive_text()
            logger.info(f"Received from {client_id}: {user_message}")
            
            if RABBITMQ_AVAILABLE and rabbitmq_manager:
                try:
                    # 提交任务到RabbitMQ
                    request_id = rabbitmq_manager.send_request(client_id, user_message)
                    
                    # Get response from RabbitMQ (with 30 second timeout)
                    response_data = rabbitmq_manager.get_response(request_id, timeout=30)
                    
                    # 错误处理
                    if isinstance(response_data, dict) and response_data.get("error"):
                        error_msg = response_data.get("message", "Unknown error")
                        await websocket.send_text(f"Error: {error_msg}")
                        continue
                    
                    # 发送AI响应
                    ai_response = response_data.get("response", "No response generated")
                    await websocket.send_text(ai_response)
                    
                except Exception as e:
                    logger.error(f"RabbitMQ task error: {e}", exc_info=True)
                    await websocket.send_text(f"Processing error: {str(e)}")
            else:
                # 后备同步处理
                try:
                    response = with_message_history.invoke(
                        {"input": user_message},
                        config={"configurable": {"session_id": client_id}}
                    )
                    await websocket.send_text(response.content)
                    
                    # 保存历史记录到Redis
                    session_history = get_session_history(client_id)
                    history_data = [
                        {"role": "user" if isinstance(msg, HumanMessage) else "assistant", 
                         "content": msg.content}
                        for msg in session_history.messages
                    ]
                    redis_client.set(f"chat_history:{client_id}", json.dumps(history_data))
                    
                except Exception as e:
                    logger.error(f"Synchronous processing error: {e}", exc_info=True)
                    await websocket.send_text(f"Error: {str(e)}")
                    
    except WebSocketDisconnect:
        logger.info(f"Client {client_id} disconnected")
    except Exception as e:
        logger.error(f"WebSocket error: {e}", exc_info=True)
        await websocket.send_text(f"System error: {str(e)}")


if __name__ == "__main__":
    import uvicorn
    logger.info("Starting service on 0.0.0.0:8008")
    uvicorn.run(app, host="0.0.0.0", port=8008)