from fastapi import FastAPI, WebSocket, HTTPException
from fastapi.responses import JSONResponse
import json
import logging
from typing import Dict, Any

from .mcp_server import MCPServer, Tool, Resource, Prompt

# Setup logger for this service
logger = logging.getLogger(__name__)

app = FastAPI(title="MCP Server", version="1.0.0")

# Global MCP server instance
mcp_server = MCPServer("AI Assistant MCP Server", "1.0.0")
mcp_server.initialize_handlers()

@app.on_event("startup")
async def startup_event():
    """Initialize the MCP server on startup"""
    # Register some example tools, resources, and prompts
    mcp_server.register_tool(Tool(
        name="summarize_text",
        description="Summarize a given text",
        input_schema={
            "type": "object",
            "properties": {
                "text": {"type": "string", "description": "The text to summarize"}
            },
            "required": ["text"]
        }
    ))
    
    mcp_server.register_tool(Tool(
        name="query_document",
        description="Query a document using RAG",
        input_schema={
            "type": "object",
            "properties": {
                "question": {"type": "string", "description": "The question to ask about the document"}
            },
            "required": ["question"]
        }
    ))
    
    mcp_server.register_resource(Resource(
        uri="file://document.txt",
        name="Sample Document",
        description="A sample document for demonstration",
        mime_type="text/plain"
    ))
    
    mcp_server.register_prompt(Prompt(
        name="code_review",
        description="Prompt for code review",
        prompt="Please review the following code and provide feedback on best practices, potential bugs, and improvements:\n\n{code}"
    ))
    
    logger.info("MCP server initialized with sample tools, resources, and prompts")

# Health check endpoint
@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {"status": "healthy", "service": "mcp_server"}

# MCP over HTTP endpoints
@app.post("/mcp")
async def mcp_request(request: Dict[str, Any]):
    """Handle MCP requests over HTTP"""
    try:
        response = await mcp_server.handle_request(request)
        return response
    except Exception as e:
        logger.error(f"Error handling MCP request: {e}")
        raise HTTPException(status_code=500, detail=str(e))

# MCP over WebSocket endpoint
@app.websocket("/mcp/ws")
async def mcp_websocket(websocket: WebSocket):
    """Handle MCP requests over WebSocket"""
    await websocket.accept()
    logger.info("MCP WebSocket connection established")
    
    try:
        while True:
            # Receive message
            data = await websocket.receive_text()
            message = json.loads(data)
            
            # Handle request
            response = await mcp_server.handle_request(message)
            
            # Send response
            await websocket.send_text(json.dumps(response))
    except Exception as e:
        logger.error(f"Error in MCP WebSocket: {e}")
    finally:
        await websocket.close()
        logger.info("MCP WebSocket connection closed")

if __name__ == "__main__":
    import uvicorn
    logger.info("Starting MCP server on 0.0.0.0:8090")
    uvicorn.run(app, host="0.0.0.0", port=8090)