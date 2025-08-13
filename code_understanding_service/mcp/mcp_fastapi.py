from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from fastapi_mcp import FastApiMCP
import logging
import sys
import os

# Configure project root and logging
project_root = r'G:\Application\my_script\work\qwen_code'
sys.path.insert(0, project_root)

log_file_path = os.path.join(project_root, 'logs', 'code_understanding_mcp_fastapi.log')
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

logger = logging.getLogger("code_understanding_mcp_fastapi")
logger.info("Initializing Code Understanding MCP service with fastapi-mcp...")

app = FastAPI(
    title="Code Understanding Service with fastapi-mcp",
    description="MCP server for code understanding service using fastapi-mcp library",
    version="1.0.0"
)

# --- Request Body ---
class CodeRequest(BaseModel):
    code: str = Field(description="The code snippet to analyze.")
    question: str = Field(description="The question about the code.")

# --- LLM Configuration ---
# Note: In a real implementation, we would import the actual analysis functionality
# For this example, we'll simulate the analysis

@app.get("/health", operation_id="health_check")
async def health_check():
    """Health check endpoint"""
    return {"status": "healthy", "service": "code_understanding_mcp_fastapi"}

@app.post("/analyze", operation_id="analyze_code")
async def analyze_code(request: CodeRequest):
    """
    Analyze a code snippet with a specific question.
    
    Args:
        request: CodeRequest object containing code and question
        
    Returns:
        dict: Contains the analysis result
    """
    try:
        logger.info(f"Analyzing code with question: {request.question}")
        
        # In a real implementation, we would call the actual analysis function
        # For this example, we'll simulate the response
        answer = f"Analysis of the code with question '{request.question}': This is a simulated response from the code understanding service."
        
        logger.info("Code analysis completed successfully")
        return {"answer": answer}
    except Exception as e:
        logger.error(f"Error in code analysis: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))

# Create and mount the MCP server
mcp = FastApiMCP(
    app,
    name="Code Understanding MCP Server",
    description="MCP server for code understanding service",
    base_url="http://localhost:8093"
)

# Mount the MCP server
mcp.mount(mount_path="/mcp")

if __name__ == "__main__":
    import uvicorn
    logger.info("Starting service on 0.0.0.0:8093")
    uvicorn.run(app, host="0.0.0.0", port=8093)