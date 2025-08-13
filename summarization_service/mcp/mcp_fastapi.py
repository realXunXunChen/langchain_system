from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from fastapi_mcp import FastApiMCP
import logging
import sys
import os

# Configure project root and logging
project_root = r'G:\Application\my_script\work\qwen_code'
sys.path.insert(0, project_root)

log_file_path = os.path.join(project_root, 'logs', 'summarization_mcp_fastapi.log')
os.makedirs(os.path.dirname(log_file_path), exist_ok=True)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(log_file_path, encoding='utf-8'),
        logging.StreamHandler(sys.stdout)
    ]
)

logger = logging.getLogger("summarization_mcp_fastapi")
logger.info("Initializing Summarization MCP service with fastapi-mcp...")

app = FastAPI(
    title="Summarization Service with fastapi-mcp",
    description="MCP server for text summarization service using fastapi-mcp library",
    version="1.0.0"
)

# --- Request Body ---
class SummarizeRequest(BaseModel):
    text: str = Field(description="The text to summarize.")
    model_alias: str = Field(default="ms-qwen-coder", description="The model to use for summarization.")

# --- LLM Configuration ---
# Note: In a real implementation, we would import the actual summarization functionality
# For this example, we'll simulate the summarization

@app.get("/health", operation_id="health_check")
async def health_check():
    """Health check endpoint"""
    return {"status": "healthy", "service": "summarization_mcp_fastapi"}

@app.post("/summarize", operation_id="summarize_text")
async def summarize_text(request: SummarizeRequest):
    """
    Summarize a text.
    
    Args:
        request: SummarizeRequest object containing text and model alias
        
    Returns:
        dict: Contains the summary result
    """
    try:
        logger.info(f"Summarizing text of length: {len(request.text)}")
        
        # In a real implementation, we would call the actual summarization function
        # For this example, we'll simulate the response
        summary = f"Summary of the text with length {len(request.text)}: This is a simulated response from the summarization service."
        
        logger.info("Text summarization completed successfully")
        return {"summary": summary}
    except Exception as e:
        logger.error(f"Error in text summarization: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))

# Create and mount the MCP server
mcp = FastApiMCP(
    app,
    name="Summarization MCP Server",
    description="MCP server for text summarization service",
    base_url="http://localhost:8095"
)

# Mount the MCP server
mcp.mount(mount_path="/mcp")

if __name__ == "__main__":
    import uvicorn
    logger.info("Starting service on 0.0.0.0:8095")
    uvicorn.run(app, host="0.0.0.0", port=8095)