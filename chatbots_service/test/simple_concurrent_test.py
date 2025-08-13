import asyncio
import websockets
import uuid

async def test_client(client_id, message):
    """Test a single client connection"""
    uri = f"ws://localhost:8008/chat?client_id={client_id}"
    try:
        async with websockets.connect(uri) as websocket:
            print(f"Client {client_id} connected")
            
            # Send message
            await websocket.send(message)
            print(f"Client {client_id} sent: {message}")
            
            # Receive response
            response = await websocket.recv()
            print(f"Client {client_id} received response")
            
            return True
    except Exception as e:
        print(f"Client {client_id} error: {e}")
        return False

async def main():
    """Test concurrent clients"""
    print("Starting concurrent clients test...")
    
    # Create 5 unique client IDs
    client_ids = [str(uuid.uuid4()) for _ in range(5)]
    
    # Messages for each client
    messages = [
        "Hello, what is your name?",
        "Can you tell me a joke?",
        "What is the capital of France?",
        "How does photosynthesis work?",
        "What are the benefits of exercise?"
    ]
    
    # Create tasks for concurrent execution
    tasks = [
        test_client(client_id, message) 
        for client_id, message in zip(client_ids, messages)
    ]
    
    # Run all tasks concurrently
    results = await asyncio.gather(*tasks, return_exceptions=True)
    
    # Print results
    print("\n--- Test Results ---")
    for i, (client_id, message, result) in enumerate(zip(client_ids, messages, results)):
        if isinstance(result, Exception):
            print(f"Client {i+1} FAILED: {result}")
        elif result:
            print(f"Client {i+1} SUCCESS")
        else:
            print(f"Client {i+1} FAILED")
    
    print("--- Test Complete ---")

if __name__ == "__main__":
    asyncio.run(main())