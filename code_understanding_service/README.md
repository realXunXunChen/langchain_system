# Code Understanding Service

## Overview

This service provides code analysis capabilities using LangChain and large language models. It accepts code snippets and questions about the code, then returns detailed explanations and analysis.

## Features

- Code analysis using LLMs through LangChain
- RESTful API endpoint for code understanding
- Structured logging for monitoring and debugging
- Health check endpoint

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

1. Start the service:
   ```
   cd langchain_system/code_understanding_service
   python start_service.bat
   ```

2. The service will be available at `http://localhost:8006`

3. Test with the provided test script:
   ```
   python test_code_analyzer.py
   ```

## Implementation Details

The service uses:
- FastAPI for the web framework
- LangChain for LLM integration
- A prompt template designed specifically for code analysis
- Logging for monitoring and debugging
