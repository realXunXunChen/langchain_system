# Summarization Service with fastapi-mcp

## Overview

This service provides text summarization capabilities using the fastapi-mcp library to automatically expose FastAPI endpoints as MCP tools.

## Features

- Automatic conversion of FastAPI endpoints to MCP tools using fastapi-mcp
- RESTful API endpoint for text summarization
- Health check endpoint
- Full MCP compliance with automatic tool discovery

## Implementation Details

The service uses:
- FastAPI for the web framework
- fastapi-mcp library to automatically expose endpoints as MCP tools
- Automatic tool discovery based on operation_id attributes

## API Endpoints

### POST /summarize (operation_id: summarize_text)

Summarize a text.

**Request Body:**
```json
{
  "text": "Text to summarize...",
  "model_alias": "ms-qwen-coder"
}
```

**Response:**
```json
{
  "summary": "Summary of the text..."
}
```

### GET /health (operation_id: health_check)

Health check endpoint.

**Response:**
```json
{
  "status": "healthy",
  "service": "summarization_mcp_fastapi"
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
   cd langchain_system/summarization_service
   python start_mcp_fastapi.bat
   ```

3. The service will be available at `http://localhost:8095`

## MCP Tools

The service automatically exposes the following tools via MCP:

1. **summarize_text**: Summarize a given text
2. **health_check**: Check the health status of the service

## Integration with LangChain

This service can be integrated with LangChain using the MCP adapter:

```python
from mcpstore import MCPStore

store = MCPStore.setup_store()
store.for_store().add_service({
    "name": "summarization",
    "url": "http://localhost:8095/mcp",
    "transport": "sse"
})

tools = store.for_store().to_langchain_tools()
```