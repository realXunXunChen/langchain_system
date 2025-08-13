# Code Understanding Service with fastapi-mcp

## Overview

This service provides code analysis capabilities using the fastapi-mcp library to automatically expose FastAPI endpoints as MCP tools.

## Features

- Automatic conversion of FastAPI endpoints to MCP tools using fastapi-mcp
- RESTful API endpoint for code understanding
- Health check endpoint
- Full MCP compliance with automatic tool discovery

## Implementation Details

The service uses:
- FastAPI for the web framework
- fastapi-mcp library to automatically expose endpoints as MCP tools
- Automatic tool discovery based on operation_id attributes

## API Endpoints

### POST /analyze (operation_id: analyze_code)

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
  "answer": "Analysis of the code with question 'What does this Python code do?': This is a simulated response from the code understanding service."
}
```

### GET /health (operation_id: health_check)

Health check endpoint.

**Response:**
```json
{
  "status": "healthy",
  "service": "code_understanding_mcp_fastapi"
}
```

### POST /mcp

MCP endpoint for tool discovery and execution.

## Usage

1. Install fastapi-mcp:
   ```
   pip install fastapi-mcp
   ```

2. Start the service:
   ```
   cd langchain_system/code_understanding_service
   python start_mcp_fastapi.bat
   ```

3. The service will be available at `http://localhost:8093`

4. Test with the provided test script:
   ```
   python test_mcp_fastapi.py
   ```

## MCP Tools

The service automatically exposes the following tools via MCP:

1. **analyze_code**: Analyze a code snippet with a specific question
2. **health_check**: Check the health status of the service

## Integration with LangChain

This service can be integrated with LangChain using the MCP adapter:

```python
from mcpstore import MCPStore

store = MCPStore.setup_store()
store.for_store().add_service({
    "name": "code-understanding",
    "url": "http://localhost:8093/mcp",
    "transport": "sse"
})

tools = store.for_store().to_langchain_tools()
```