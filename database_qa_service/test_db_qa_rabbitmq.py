import asyncio
import aiohttp
import json
import sys
import os
import time

# Add the project root to the path
project_root = r'G:\\Application\\my_script\\work\\qwen_code'
sys.path.insert(0, project_root)

async def test_rest_api():
    \"\"\"Test the REST API endpoint\"\"\"
    url = "http://localhost:8005/query"
    
    # Test questions
    test_questions = [
        "Who has the highest salary?",
        "What is the average salary of all employees?",
        "List all employees with their salaries in descending order.",
        "How many employees are there in the company?"
    ]
    
    async with aiohttp.ClientSession() as session:
        print("Testing REST API endpoint...")
        
        for i, question in enumerate(test_questions, 1):
            try:
                payload = {
                    "question": question
                }
                
                start_time = time.time()
                async with session.post(url, json=payload) as response:
                    end_time = time.time()
                    
                    if response.status == 200:
                        result = await response.json()
                        print(f"Test {i} SUCCESS - Time: {end_time - start_time:.2f}s")
                        print(f"  Question: {question}")
                        print(f"  Answer: {result.get('answer', 'No answer')[:100]}...")
                        print(f"  SQL: {result.get('generated_sql', 'No SQL')[:50]}...")
                        print()
                    else:
                        print(f"Test {i} FAILED - Status: {response.status}")
                        error_text = await response.text()
                        print(f"  Error: {error_text}")
                        
            except Exception as e:
                print(f"Test {i} ERROR: {e}")

async def test_websocket():
    \"\"\"Test the WebSocket endpoint\"\"\"
    import websockets
    
    uri = "ws://localhost:8005/query-stream"
    
    # Test questions
    test_questions = [
        "Who has the lowest salary?",
        "What is the total salary expense for the company?"
    ]
    
    try:
        async with websockets.connect(uri) as websocket:
            print("\nTesting WebSocket endpoint...")
            
            for i, question in enumerate(test_questions, 1):
                try:
                    # Send request as JSON
                    request_data = {
                        "question": question
                    }
                    
                    start_time = time.time()
                    await websocket.send(json.dumps(request_data))
                    
                    # Receive response
                    response = await websocket.recv()
                    end_time = time.time()
                    
                    print(f"WebSocket Test {i} SUCCESS - Time: {end_time - start_time:.2f}s")
                    print(f"  Question: {question}")
                    print(f"  Response: {response[:100]}...")
                    print()
                    
                except Exception as e:
                    print(f"WebSocket Test {i} ERROR: {e}")
                    
    except Exception as e:
        print(f"WebSocket connection ERROR: {e}")

async def test_concurrent_requests():
    \"\"\"Test concurrent requests to verify message queue handling\"\"\"
    url = "http://localhost:8005/query"
    
    # Test questions
    test_questions = [
        "Who has the highest salary?",
        "What is the average salary?",
        "List all employees",
        "Count employees",
        "Find employees with salary > 80000"
    ]
    
    async with aiohttp.ClientSession() as session:
        print("\nTesting concurrent requests...")
        
        # Create tasks for concurrent execution
        tasks = []
        for i, question in enumerate(test_questions):
            payload = {
                "question": question
            }
            task = asyncio.create_task(send_request(session, url, payload, i+1))
            tasks.append(task)
        
        # Record start time
        start_time = time.time()
        
        # Run all tasks concurrently
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        # Record end time
        end_time = time.time()
        
        # Print results
        success_count = sum(1 for result in results if result is True)
        print(f"\nConcurrent Requests Results:")
        print(f"  Total requests: {len(test_questions)}")
        print(f"  Successful: {success_count}")
        print(f"  Failed: {len(test_questions) - success_count}")
        print(f"  Total time: {end_time - start_time:.2f} seconds")

async def send_request(session, url, payload, request_id):
    \"\"\"Send a single request and return success status\"\"\"
    try:
        async with session.post(url, json=payload, timeout=aiohttp.ClientTimeout(total=120)) as response:
            if response.status == 200:
                result = await response.json()
                print(f"Concurrent Request {request_id} SUCCESS")
                return True
            else:
                print(f"Concurrent Request {request_id} FAILED - Status: {response.status}")
                return False
    except Exception as e:
        print(f"Concurrent Request {request_id} ERROR: {e}")
        return False

async def main():
    \"\"\"Run all tests\"\"\"
    print("Starting Database QA Service Tests (RabbitMQ version)")
    print("=" * 50)
    
    # Test REST API
    await test_rest_api()
    
    # Test WebSocket
    await test_websocket()
    
    # Test concurrent requests
    await test_concurrent_requests()
    
    print("\n" + "=" * 50)
    print("All tests completed!")

if __name__ == "__main__":
    # Add the project root to the Python path
    project_root = r'G:\\Application\\my_script\\work\\qwen_code'
    sys.path.insert(0, project_root)
    
    asyncio.run(main())