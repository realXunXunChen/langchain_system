import json
import time
import logging
import redis
from langchain_system.chatbots_service.celery_app import celery_app
from langchain_core.messages import HumanMessage, AIMessage
from langchain_core.runnables.history import RunnableWithMessageHistory
from langchain_community.chat_message_histories import ChatMessageHistory
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_openai import ChatOpenAI
from typing import Dict

# Setup logger for this module
logger = logging.getLogger(__name__)

# Redis Configuration
REDIS_HOST = '101.132.123.161'
REDIS_PORT = 6379
REDIS_PASSWORD = 'Cxx159144031'
REDIS_DB = 0

# Initialize Redis client
redis_client = redis.Redis(
    host=REDIS_HOST,
    port=REDIS_PORT,
    password=REDIS_PASSWORD,
    db=REDIS_DB,
    decode_responses=False
)

# Initialize LLM
llm = ChatOpenAI(
    model_name="ms-qwen-coder",
    openai_api_key="sk-yA0kvtU5_bx34Eyr-B_4Xg",
    openai_api_base="http://localhost:4000/v1",
    temperature=0.7,
    max_retries=5,
    request_timeout=30
)

# Define the prompt template
prompt = ChatPromptTemplate.from_messages([
    ("system", "You are a helpful AI assistant."),
    MessagesPlaceholder(variable_name="history"),
    ("human", "{input}"),
])

# Create the chain
chain = prompt | llm

# Message history store (Redis-backed)
store: Dict[str, ChatMessageHistory] = {}

def get_session_history(session_id: str) -> ChatMessageHistory:
    """Get or create chat history for a session from Redis"""
    if session_id not in store:
        history_key = f"chat_history:{session_id}"
        raw_history = redis_client.get(history_key)
        
        if raw_history:
            messages_data = json.loads(raw_history.decode('utf-8'))
            loaded_messages = []
            for msg_data in messages_data:
                if msg_data["role"] == "user":
                    loaded_messages.append(HumanMessage(content=msg_data["content"]))
                elif msg_data["role"] == "assistant":
                    loaded_messages.append(AIMessage(content=msg_data["content"]))
            store[session_id] = ChatMessageHistory(messages=loaded_messages)
            logger.info(f"Loaded history for session: {session_id}")
        else:
            store[session_id] = ChatMessageHistory()
            logger.info(f"Created new history for session: {session_id}")
    return store[session_id]

# Create the chain with message history
with_message_history = RunnableWithMessageHistory(
    chain,
    get_session_history,
    input_messages_key="input",
    history_messages_key="history",
)

@celery_app.task(bind=True, name='chatbot.process_message')
def process_chat_message(self, client_id, message):
    """
    Process a chat message using the actual LangChain functionality
    
    Args:
        client_id (str): Unique identifier for the client
        message (str): The user's message
    
    Returns:
        dict: Contains the AI response and history information
    """
    try:
        # Update task state
        self.update_state(
            state='PROGRESS',
            meta={'status': f'Processing message for client {client_id}'}
        )
        
        logger.info(f"Starting AI processing for client {client_id}")
        start_time = time.time()
        
        # Invoke the LangChain with message history
        response = with_message_history.invoke(
            {"input": message},
            config={"configurable": {"session_id": client_id}}
        )
        
        # Get AI response content
        ai_response = response.content
        
        duration = time.time() - start_time
        logger.info(f"Finished processing in {duration:.2f} seconds")
        
        # Save updated history to Redis
        session_history = get_session_history(client_id)
        updated_messages = []
        for msg in session_history.messages:
            role = "user" if isinstance(msg, HumanMessage) else "assistant"
            updated_messages.append({"role": role, "content": msg.content})
        
        redis_client.set(
            f"chat_history:{client_id}", 
            json.dumps(updated_messages),
            ex=86400  # Expire after 1 day
        )
        
        return {
            "client_id": client_id,
            "user_message": message,
            "ai_response": ai_response,
            "processing_time": duration,
            "user_msg_for_history": message,
            "ai_msg_for_history": ai_response
        }
        
    except Exception as e:
        logger.error(f"Error processing chat message: {e}", exc_info=True)
        return {
            "error": True,
            "message": str(e),
            "client_id": client_id
        }