from fastapi import FastAPI
import logging
import sys
import os
from typing import Dict, Any

# Configure project root
project_root = r'G:\Application\my_script\work\qwen_code'
sys.path.insert(0, project_root)

# Setup logger for this service
logger = logging.getLogger(__name__)

app = FastAPI(title="Summarization Service with MCP", version="1.0.0")

# Import Celery components
try:
    from .tasks import celery_app, process_text_summarization
    CELERY_AVAILABLE = True
    logger.info("Celery is available for MCP wrapper")
except ImportError as e:
    logger.warning(f"Celery import failed: {e}")
    CELERY_AVAILABLE = False
    celery_app = None
    process_text_summarization = None

# Lazy initialization of LLM client for fallback
llm_client = None

def initialize_llm_client():
    """Initialize LLM client lazily to avoid import issues"""
    global llm_client
    
    if llm_client is None:
        try:
            logger.info("Initializing LLM client for fallback...")
            from langchain_system.llm_client import get_completion
            llm_client = get_completion
            logger.info("LLM client initialized successfully for fallback")
        except Exception as e:
            logger.error(f"Error initializing LLM client for fallback: {e}", exc_info=True)
            raise

@app.on_event("startup")
async def startup_event():
    """Initialize the service"""
    logger.info("Summarization MCP wrapper initialized")

# Health check endpoint
@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {"status": "healthy", "service": "summarization_mcp_wrapper"}

# MCP endpoint
@app.post("/mcp")
async def mcp_request(request: Dict[str, Any]):
    """Handle MCP requests"""
    try:
        method = request.get("method")
        params = request.get("params", {})
        
        if method == "tools/list":
            return {
                "jsonrpc": "2.0",
                "id": request.get("id"),
                "result": {
                    "tools": [
                        {
                            "name": "summarize_text",
                            "description": "Summarize a given text",
                            "input_schema": {
                                "type": "object",
                                "properties": {
                                    "text": {"type": "string", "description": "The text to summarize"},
                                    "model_alias": {"type": "string", "description": "The model to use for summarization", "default": "ms-qwen-coder"}
                                },
                                "required": ["text"]
                            }
                        }
                    ]
                }
            }
        elif method == "resources/list":
            return {
                "jsonrpc": "2.0",
                "id": request.get("id"),
                "result": {
                    "resources": [
                        {
                            "uri": "text://samples",
                            "name": "Sample Texts",
                            "description": "Collection of sample texts for demonstration",
                            "mime_type": "text/plain"
                        }
                    ]
                }
            }
        elif method == "prompts/list":
            return {
                "jsonrpc": "2.0",
                "id": request.get("id"),
                "result": {
                    "prompts": [
                        {
                            "name": "summarization_prompt",
                            "description": "Prompt template for text summarization",
                            "prompt": "Please summarize the following text in Chinese:\n\n{text}"
                        }
                    ]
                }
            }
        elif method == "tools/call":
            name = params.get("name")
            arguments = params.get("arguments", {})
            
            if name == "summarize_text":
                text = arguments.get("text")
                model_alias = arguments.get("model_alias", "ms-qwen-coder")
                
                try:
                    if CELERY_AVAILABLE and process_text_summarization:
                        # Submit task to Celery
                        task = process_text_summarization.delay(text, model_alias)
                        
                        # Wait for task completion (30 second timeout)
                        result = task.get(timeout=30)
                        
                        # Error handling
                        if isinstance(result, dict) and result.get("error"):
                            error_msg = result.get("message", "Unknown error")
                            return {
                                "jsonrpc": "2.0",
                                "id": request.get("id"),
                                "error": {
                                    "code": -32603,
                                    "message": f"Error summarizing text: {error_msg}"
                                }
                            }
                        
                        # Return summary result
                        summary = result.get("summary", "No summary generated")
                        return {
                            "jsonrpc": "2.0",
                            "id": request.get("id"),
                            "result": {
                                "content": [{
                                    "type": "text",
                                    "text": summary
                                }]
                            }
                        }
                    else:
                        # Fallback to synchronous processing
                        logger.warning("Celery not available, using fallback synchronous processing in MCP wrapper")
                        
                        # Initialize LLM client if not already done
                        initialize_llm_client()
                        
                        # Create prompt
                        prompt = f"请用中文总结以下文本内容：{text}"
                        messages = [{"role": "user", "content": prompt}]
                        
                        # Get completion from LLM
                        response = llm_client(model_alias, messages)
                        summary = response.choices[0].message.content
                        
                        logger.info("Text summarization completed successfully (fallback mode in MCP wrapper)")
                        
                        return {
                            "jsonrpc": "2.0",
                            "id": request.get("id"),
                            "result": {
                                "content": [{
                                    "type": "text",
                                    "text": summary
                                }]
                            }
                        }
                except Exception as e:
                    logger.error(f"Error in text summarization: {e}")
                    return {
                        "jsonrpc": "2.0",
                        "id": request.get("id"),
                        "error": {
                            "code": -32603,
                            "message": f"Error summarizing text: {str(e)}"
                        }
                    }
            else:
                return {
                    "jsonrpc": "2.0",
                    "id": request.get("id"),
                    "error": {
                        "code": -32601,
                        "message": f"Tool not found: {name}"
                    }
                }
        else:
            return {
                "jsonrpc": "2.0",
                "id": request.get("id"),
                "error": {
                    "code": -32601,
                    "message": f"Method not found: {method}"
                }
            }
    except Exception as e:
        logger.error(f"Error handling MCP request: {e}")
        return {
            "jsonrpc": "2.0",
            "id": request.get("id"),
            "error": {
                "code": -32603,
                "message": str(e)
            }
        }

if __name__ == "__main__":
    import uvicorn
    logger.info("Starting Summarization MCP wrapper on 0.0.0.0:8094")
    uvicorn.run(app, host="0.0.0.0", port=8094)