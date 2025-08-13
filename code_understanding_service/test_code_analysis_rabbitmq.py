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
    url = \"http://localhost:8006/analyze\"
    
    # Test code and questions
    test_cases = [
        {
            \"code\": \"def fibonacci(n):\\n    if n <= 1:\\n        return n\\n    return fibonacci(n-1) + fibonacci(n-2)\",
            \"question\": \"What does this function do and what is its time complexity?\"
        },
        {
            \"code\": \"class Stack:\\n    def __init__(self):\\n        self.items = []\\n    \\n    def push(self, item):\\n        self.items.append(item)\\n    \\n    def pop(self):\\n        if not self.is_empty():\\n            return self.items.pop()\\n        return None\\n    \\n    def is_empty(self):\\n        return len(self.items) == 0\",
            \"question\": \"Explain the implementation of this stack class.\"
        }
    ]
    
    async with aiohttp.ClientSession() as session:
        print(\"Testing REST API endpoint...\")
        
        for i, test_case in enumerate(test_cases, 1):
            try:
                start_time = time.time()
                async with session.post(url, json=test_case) as response:
                    end_time = time.time()
                    
                    if response.status == 200:
                        result = await response.json()
                        print(f\"Test {i} SUCCESS - Time: {end_time - start_time:.2f}s\")
                        print(f\"  Answer: {result.get('answer', 'No answer')[:100]}...\")
                    else:
                        print(f\"Test {i} FAILED - Status: {response.status}\")
                        error_text = await response.text()
                        print(f\"  Error: {error_text}\")
                        
            except Exception as e:
                print(f\"Test {i} ERROR: {e}\")

async def test_websocket():
    \"\"\"Test the WebSocket endpoint\"\"\"
    import websockets
    
    uri = \"ws://localhost:8006/analyze-stream\"
    
    # Test code and questions
    test_cases = [
        {
            \"code\": \"def bubble_sort(arr):\\n    n = len(arr)\\n    for i in range(n):\\n        for j in range(0, n-i-1):\\n            if arr[j] > arr[j+1]:\\n                arr[j], arr[j+1] = arr[j+1], arr[j]\\n    return arr\",
            \"question\": \"Explain how this bubble sort algorithm works.\"
        }
    ]
    
    try:
        async with websockets.connect(uri) as websocket:
            print(\"\\nTesting WebSocket endpoint...\")
            
            for i, test_case in enumerate(test_cases, 1):
                try:
                    start_time = time.time()
                    await websocket.send(json.dumps(test_case))
                    
                    # Receive response
                    response = await websocket.recv()
                    end_time = time.time()
                    
                    print(f\"WebSocket Test {i} SUCCESS - Time: {end_time - start_time:.2f}s\")
                    print(f\"  Answer: {response[:100]}...\")
                    
                except Exception as e:
                    print(f\"WebSocket Test {i} ERROR: {e}\")
                    
    except Exception as e:
        print(f\"WebSocket connection ERROR: {e}\")

async def test_concurrent_requests():
    \"\"\"Test concurrent requests to verify message queue handling\"\"\"
    url = \"http://localhost:8006/analyze\"
    
    # Test code and questions
    test_cases = [
        {
            \"code\": \"def factorial(n):\\n    if n == 0:\\n        return 1\\n    return n * factorial(n-1)\",
            \"question\": \"What is the time complexity of this recursive factorial function?\"
        },
        {
            \"code\": \"def binary_search(arr, target):\\n    left, right = 0, len(arr) - 1\\n    while left <= right:\\n        mid = (left + right) // 2\\n        if arr[mid] == target:\\n            return mid\\n        elif arr[mid] < target:\\n            left = mid + 1\\n        else:\\n            right = mid - 1\\n    return -1\",
            \"question\": \"Explain the binary search algorithm and its time complexity.\"
        },
        {
            \"code\": \"def merge_sort(arr):\\n    if len(arr) <= 1:\\n        return arr\\n    mid = len(arr) // 2\\n    left = merge_sort(arr[:mid])\\n    right = merge_sort(arr[mid:])\\n    return merge(left, right)\",
            \"question\": \"How does merge sort work and what is its time complexity?\"
        }
    ]
    
    async with aiohttp.ClientSession() as session:
        print(\"\\nTesting concurrent requests...\")
        
        # Create tasks for concurrent execution
        tasks = []
        for i, test_case in enumerate(test_cases):
            task = asyncio.create_task(send_request(session, url, test_case, i+1))
            tasks.append(task)
        
        # Record start time
        start_time = time.time()
        
        # Run all tasks concurrently
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        # Record end time
        end_time = time.time()
        
        # Print results
        success_count = sum(1 for result in results if result is True)
        print(f\"\\nConcurrent Requests Results:\")
        print(f\"  Total requests: {len(test_cases)}\")
        print(f\"  Successful: {success_count}\")
        print(f\"  Failed: {len(test_cases) - success_count}\")
        print(f\"  Total time: {end_time - start_time:.2f} seconds\")

async def send_request(session, url, payload, request_id):
    \"\"\"Send a single request and return success status\"\"\"
    try:
        async with session.post(url, json=payload, timeout=aiohttp.ClientTimeout(total=120)) as response:
            if response.status == 200:
                result = await response.json()
                print(f\"Concurrent Request {request_id} SUCCESS\")
                return True
            else:
                print(f\"Concurrent Request {request_id} FAILED - Status: {response.status}\")
                return False
    except Exception as e:
        print(f\"Concurrent Request {request_id} ERROR: {e}\")
        return False

async def main():
    \"\"\"Run all tests\"\"\"
    print(\"Starting Code Understanding Service Tests (RabbitMQ version)\")
    print(\"=\" * 50)
    
    # Test REST API
    await test_rest_api()
    
    # Test WebSocket
    await test_websocket()
    
    # Test concurrent requests
    await test_concurrent_requests()
    
    print(\"\\n\" + \"=\" * 50)
    print(\"All tests completed!\")

if __name__ == \"__main__\":
    # Add the project root to the Python path
    project_root = r'G:\\Application\\my_script\\work\\qwen_code'
    sys.path.insert(0, project_root)
    
    asyncio.run(main())