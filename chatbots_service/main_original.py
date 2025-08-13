from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from pydantic import BaseModel
import sys
import os
import redis
import json
from typing import Dict

# Add the parent directory to the path to allow imports
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from langchain_core.messages import HumanMessage, AIMessage
from langchain_core.runnables.history import RunnableWithMessageHistory
from langchain_core.chat_history import BaseChatMessageHistory
from langchain_community.chat_message_histories import ChatMessageHistory
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_openai import ChatOpenAI

app = FastAPI()

# --- Redis Connection ---
redis_client = redis.Redis(host='101.132.123.161', port=6379, password='Cxx159144031', db=0)

# Test Redis connection at startup
try:
    redis_client.ping()
    print("Successfully connected to Redis!")
except redis.exceptions.ConnectionError as e:
    print(f"ERROR: Could not connect to Redis: {e}")
    sys.exit(1) # Exit if Redis connection fails

# --- LLM Wrapper for LangChain ---
llm = ChatOpenAI(
    model_name="ms-qwen-coder",
    openai_api_key="sk-yA0kvtU5_bx34Eyr-B_4Xg", # Virtual key
    openai_api_base="http://localhost:4000/v1", # Points to our proxy
    temperature=0.7
)

# --- Message History Store (Redis-backed) ---
store: Dict[str, BaseChatMessageHistory] = {}

def get_session_history(session_id: str) -> BaseChatMessageHistory:
    if session_id not in store:
        # Load from Redis if exists, otherwise create new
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
        else:
            store[session_id] = ChatMessageHistory()
    return store[session_id]

# --- Chatbot Chain ---
# Define the prompt template
prompt = ChatPromptTemplate.from_messages([
    ("system", "You are a helpful AI assistant."),
    MessagesPlaceholder(variable_name="history"),
    ("human", "{input}"),
])

# Create the chain with message history
chain = prompt | llm

with_message_history = RunnableWithMessageHistory(
    chain,
    get_session_history,
    input_messages_key="input",
    history_messages_key="history",
)

# --- WebSocket Endpoint ---
@app.websocket("/chat")
async def websocket_endpoint(websocket: WebSocket, client_id: str):
    await websocket.accept()
    print(f"Client #{client_id} connected.")
    try:
        while True:
            user_message = await websocket.receive_text()
            print(f"Received from client #{client_id}: {user_message}")
            
            # Invoke the chain with message history
            response_stream = with_message_history.stream(
                {"input": user_message}, config={"configurable": {"session_id": client_id}}
            )
            
            ai_response_content = ""
            for chunk in response_stream:
                ai_response_content += chunk.content
                # Optionally, send partial responses if needed for streaming UI
                # await websocket.send_text(chunk.content)
            
            print(f"Sending response to client #{client_id}: {ai_response_content}")
            await websocket.send_text(ai_response_content)

            # Save updated history to Redis after each turn
            session_history = get_session_history(client_id)
            updated_messages = []
            for msg in session_history.messages:
                updated_messages.append({"role": msg.type, "content": msg.content})
            redis_client.set(f"chat_history:{client_id}", json.dumps(updated_messages))

    except WebSocketDisconnect:
        print(f"Client #{client_id} disconnected.")
    except Exception as e:
        print(f"Error in websocket for client #{client_id}: {e}", file=sys.stderr) # Print to stderr for visibility
        await websocket.send_text(f"Error: {e}")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8008)
