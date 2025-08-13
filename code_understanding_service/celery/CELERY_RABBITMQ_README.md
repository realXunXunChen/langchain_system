# Code Understanding Service with Celery and RabbitMQ

## Overview

This service provides code analysis capabilities using LangChain and large language models, with asynchronous task processing via Celery and RabbitMQ.

## Features

- Asynchronous code analysis using Celery workers
- RabbitMQ as the message broker for task queuing
- Fallback to synchronous processing if Celery is not available
- RESTful API endpoint for code understanding
- Structured logging for monitoring and debugging
- Health check endpoint

## Architecture

```mermaid
graph TD
    A[Client] --> B[FastAPI Service]
    B --> C{Celery Available?}
    C -->|Yes| D[Celery Task Queue]
    C -->|No| E[Synchronous Processing]
    D --> F[RabbitMQ Broker]
    F --> G[Celery Worker]
    G --> H[LLM Processing]
    H --> G
    G --> F
    F --> D
    D --> B
    E --> H
    H --> E
```

## API Endpoints

### POST /analyze

Analyze a code snippet with a specific question.

**Request Body:**
```json
{
  "code": "def fibonacci(n):\n    a, b = 0, 1\n    for _ in range(n):\n        yield a\n        a, b = b, a + b",
  "question": "What does this Python code do?"
}
```

**Response:**
```json
{
  "answer": "This Python code implements a generator function that produces the Fibonacci sequence..."
}
```

### GET /health

Health check endpoint.

**Response:**
```json
{
  "status": "healthy",
  "service": "code_understanding_service"
}
```

## Usage

### With Celery (Recommended)

1. Start RabbitMQ server (already running on 101.132.123.161)

2. Start Celery worker:
   ```
   cd langchain_system/code_understanding_service
   python start_celery_worker.bat
   ```

3. Start the main service:
   ```
   cd langchain_system/code_understanding_service
   python start_service.bat
   ```

4. The service will be available at `http://localhost:8006`

5. Test with the provided test script:
   ```
   python test_code_analyzer.py
   ```

### Without Celery (Fallback mode)

If Celery is not available, the service will automatically fall back to synchronous processing.

## Implementation Details

The service uses:
- FastAPI for the web framework
- Celery for asynchronous task processing
- RabbitMQ as the message broker
- LangChain for LLM integration
- A prompt template designed specifically for code analysis
- Logging for monitoring and debugging

## Troubleshooting

### "SystemError: unknown opcode" Error

This error typically occurs due to Python bytecode incompatibility, often caused by:

1. Mixed package installations (some packages installed globally, others in conda environment)
2. Version mismatches between packages
3. Corrupted bytecode cache

**Solutions:**

1. **Clean bytecode cache:**
   ```
   cd G:\Application\my_script\work\qwen_code
   del /s /q *.pyc *.pyo __pycache__
   ```

2. **Check environment consistency:**
   ```
   python check_environment.py
   ```

3. **Reinstall packages in the correct environment:**
   ```
   conda activate ai
   pip uninstall pydantic langchain langchain-openai
   conda install pydantic=1.10.12
   pip install langchain==0.2.0 langchain-openai==0.1.1
   ```

4. **If issues persist, create a new environment:**
   ```
   conda create -n ai_new python=3.9
   conda activate ai_new
   conda install pydantic=1.10.12
   pip install langchain==0.2.0 langchain-openai==0.1.1 celery==5.3.6 fastapi==0.108.0 uvicorn[standard]==0.25.0
   ```

### Worker fails to start

If the Celery worker fails to start:

1. Check that RabbitMQ is running on 101.132.123.161:5672
2. Verify the connection credentials in `celery_config.py`
3. Ensure all dependencies are installed in the correct environment
4. Check the logs in `logs/celery_code_understanding_worker.log`

### Task processing timeouts

If tasks are timing out:

1. Increase the timeout value in the main service when calling `task.get(timeout=30)`
2. Check if the LLM API is responding slowly
3. Verify network connectivity to the LLM service at `http://localhost:4000/v1`