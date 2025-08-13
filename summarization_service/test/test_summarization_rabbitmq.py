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
    url = "http://localhost:8001/summarize-api"
    
    # Test texts
    test_texts = [
        "人工智能是计算机科学的一个分支，它企图了解智能的实质，并生产出一种新的能以人类智能相似的方式做出反应的智能机器。该领域的研究包括机器人、语言识别、图像识别、自然语言处理和专家系统等。",
        "Python是一种解释型、面向对象、动态数据类型的高级程序设计语言。Python由Guido van Rossum于1989年底发明，第一个公开发行版发行于1991年。像Perl语言一样，Python源代码同样遵循GPL协议。",
        "FastAPI是一个现代、快速（高性能）的Web框架，用于构建API，基于Python 3.7+的标准类型提示。它的主要特点是快速编码、减少错误和直观性强。"
    ]
    
    async with aiohttp.ClientSession() as session:
        print("Testing REST API endpoint...")
        
        for i, text in enumerate(test_texts, 1):
            try:
                payload = {
                    "text": text,
                    "model_alias": "qwen-local"
                }
                
                start_time = time.time()
                async with session.post(url, json=payload) as response:
                    end_time = time.time()
                    
                    if response.status == 200:
                        result = await response.json()
                        print(f"Test {i} SUCCESS - Time: {end_time - start_time:.2f}s")
                        print(f"  Summary: {result.get('summary', 'No summary')[:100]}...")
                    else:
                        print(f"Test {i} FAILED - Status: {response.status}")
                        error_text = await response.text()
                        print(f"  Error: {error_text}")
                        
            except Exception as e:
                print(f"Test {i} ERROR: {e}")

async def test_websocket():
    \"\"\"Test the WebSocket endpoint\"\"\"
    import websockets
    
    uri = "ws://localhost:8001/summarize"
    
    # Test texts
    test_texts = [
        "机器学习是人工智能的一个分支，它使计算机能够从数据中学习并做出决策或预测，而无需明确编程来执行特定任务。",
        "深度学习是机器学习的一个子集，它模仿人脑的工作方式来学习数据中的模式，使用多层神经网络进行复杂的模式识别。"
    ]
    
    try:
        async with websockets.connect(uri) as websocket:
            print("\nTesting WebSocket endpoint...")
            
            for i, text in enumerate(test_texts, 1):
                try:
                    # Send request as JSON
                    request_data = {
                        "text": text,
                        "model_alias": "qwen-local"
                    }
                    
                    start_time = time.time()
                    await websocket.send(json.dumps(request_data))
                    
                    # Receive response
                    response = await websocket.recv()
                    end_time = time.time()
                    
                    print(f"WebSocket Test {i} SUCCESS - Time: {end_time - start_time:.2f}s")
                    print(f"  Summary: {response[:100]}...")
                    
                except Exception as e:
                    print(f"WebSocket Test {i} ERROR: {e}")
                    
    except Exception as e:
        print(f"WebSocket connection ERROR: {e}")

async def test_concurrent_requests():
    \"\"\"Test concurrent requests to verify message queue handling\"\"\"
    url = "http://localhost:8001/summarize-api"
    
    # Test texts
    test_texts = [
        "并发处理是计算机系统中同时执行多个计算的能力，可以提高系统性能和响应速度。",
        "分布式系统是由多台计算机组成的系统，这些计算机通过网络连接并协同工作以完成共同的任务。",
        "微服务架构是一种将单一应用程序开发为一套小型服务的方法，每个服务运行在自己的进程中。",
        "容器化技术允许将应用程序及其依赖项打包在一起，确保在不同环境中的一致性。",
        "API网关是微服务架构中的入口点，负责请求路由、组合和协议转换。"
    ]
    
    async with aiohttp.ClientSession() as session:
        print("\nTesting concurrent requests...")
        
        # Create tasks for concurrent execution
        tasks = []
        for i, text in enumerate(test_texts):
            payload = {
                "text": text,
                "model_alias": "qwen-local"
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
        print(f"  Total requests: {len(test_texts)}")
        print(f"  Successful: {success_count}")
        print(f"  Failed: {len(test_texts) - success_count}")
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
    print("Starting Summarization Service Tests (RabbitMQ version)")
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