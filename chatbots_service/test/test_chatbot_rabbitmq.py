import asyncio
import websockets
import json
import sys
import os

# Add the project root to the path
project_root = r'G:\Application\my_script\work\qwen_code'
sys.path.insert(0, project_root)

# Configure stdout to use UTF-8 encoding
sys.stdout.reconfigure(encoding='utf-8')

async def test_chatbot():
    uri = "ws://localhost:8008/chat?client_id=test_user_rabbitmq"
    try:
        async with websockets.connect(uri) as websocket:
            print("Connected to chatbot service (RabbitMQ version).")

            # Test 1: Initial greeting
            message_1 = "Hello, what is your name?"
            print(f"Sending: {message_1}")
            await websocket.send(message_1)
            response_1 = await websocket.recv()
            print(f"Received: {response_1}")

            # Test 2: Follow-up question (testing memory)
            message_2 = "Can you tell me a joke?"
            print(f"Sending: {message_2}")
            await websocket.send(message_2)
            response_2 = await websocket.recv()
            print(f"Received: {response_2}")

            # Test 3: Another follow-up
            message_3 = "That's funny! What else can you do?"
            print(f"Sending: {message_3}")
            await websocket.send(message_3)
            response_3 = await websocket.recv()
            print(f"Received: {response_3}")

            print("--- Test Complete ---")

    except Exception as e:
        print(f"--- FAILED ---")
        print(f"An error occurred: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    # Add the project root to the Python path
    project_root = r'G:\Application\my_script\work\qwen_code'
    sys.path.insert(0, project_root)
    
    asyncio.run(test_chatbot())