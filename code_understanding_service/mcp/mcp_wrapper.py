from fastapi import FastAPI
import logging
import sys
# import os
from typing import Dict, Any

# Configure project root
project_root = r'G:\Application\my_script\work\qwen_code'
sys.path.insert(0, project_root)

# Setup logger for this service
logger = logging.getLogger(__name__)

app = FastAPI(title="Code Understanding Service with MCP", version="1.0.0")

# Import Celery components
try:
    from .tasks import celery_app, process_code_analysis
    CELERY_AVAILABLE = True
    logger.info("Celery is available for MCP wrapper")
except ImportError as e:
    logger.warning(f"Celery import failed: {e}")
    CELERY_AVAILABLE = False
    celery_app = None
    process_code_analysis = None

# Lazy initialization of LangChain components for fallback
llm = None
code_analysis_chain = None

def initialize_langchain_components():
    """Initialize LangChain components lazily to avoid import issues"""
    global llm, code_analysis_chain
    
    if llm is None or code_analysis_chain is None:
        try:
            logger.info("Initializing LangChain components for fallback...")
            from langchain_openai import ChatOpenAI
            from langchain_core.prompts import ChatPromptTemplate
            
            # LLM Configuration
            llm = ChatOpenAI(
                model_name="ms-qwen-coder",
                openai_api_key="sk-yA0kvtU5_bx34Eyr-B_4Xg",
                openai_api_base="http://localhost:4000/v1",
                temperature=0.2,
                max_retries=3
            )
            
            # Prompt Template
            code_prompt = ChatPromptTemplate.from_messages([
                ("system", "You are an expert code analyst. Your task is to analyze code snippets and answer questions about them accurately and concisely."),
                ("human", """
                Please analyze the following code snippet and answer the question about it.
                Provide a clear and concise explanation.

                CODE:
                ```python
                {code}
                ```

                QUESTION: {question}
                
                When analyzing the code, please consider:
                1. What the code does functionally
                2. Key algorithms or patterns used
                3. Time/space complexity if relevant
                4. Potential improvements or issues
                """)
            ])
            
            # Create chain
            from langchain_core.runnables import RunnablePassthrough
            code_analysis_chain = (
                {"code": lambda x: x["code"], "question": lambda x: x["question"]}
                | code_prompt
                | llm
            )
            
            logger.info("LangChain components initialized successfully for fallback")
        except Exception as e:
            logger.error(f"Error initializing LangChain components for fallback: {e}", exc_info=True)
            raise

@app.on_event("startup")
async def startup_event():
    """Initialize the service"""
    logger.info("Code Understanding MCP wrapper initialized")

# Health check endpoint
@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {"status": "healthy", "service": "code_understanding_mcp_wrapper"}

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
                            "name": "analyze_code",
                            "description": "Analyze a code snippet and answer questions about it",
                            "input_schema": {
                                "type": "object",
                                "properties": {
                                    "code": {"type": "string", "description": "The code snippet to analyze"},
                                    "question": {"type": "string", "description": "The question about the code"}
                                },
                                "required": ["code", "question"]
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
                            "uri": "code://snippets",
                            "name": "Code Snippets",
                            "description": "Collection of code snippets available for analysis",
                            "mime_type": "application/json"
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
                            "name": "code_analysis_prompt",
                            "description": "Prompt template for code analysis",
                            "prompt": "Please analyze the following code snippet and answer the question about it.\n\nCODE:\n```python\n{code}\n```\n\nQUESTION: {question}"
                        }
                    ]
                }
            }
        elif method == "tools/call":
            name = params.get("name")
            arguments = params.get("arguments", {})
            
            if name == "analyze_code":
                code = arguments.get("code")
                question = arguments.get("question")
                
                try:
                    if CELERY_AVAILABLE and process_code_analysis:
                        # Submit task to Celery
                        task = process_code_analysis.delay(code, question)
                        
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
                                    "message": f"Error analyzing code: {error_msg}"
                                }
                            }
                        
                        # Return analysis result
                        analysis_result = result.get("analysis_result", "No result generated")
                        return {
                            "jsonrpc": "2.0",
                            "id": request.get("id"),
                            "result": {
                                "content": [{
                                    "type": "text",
                                    "text": analysis_result
                                }]
                            }
                        }
                    else:
                        # Fallback to synchronous processing
                        logger.warning("Celery not available, using fallback synchronous processing in MCP wrapper")
                        
                        # Initialize LangChain components if not already done
                        initialize_langchain_components()
                        
                        # Run the chain
                        response = code_analysis_chain.invoke({
                            "code": code,
                            "question": question
                        })
                        
                        answer = response.content
                        logger.info("Code analysis completed successfully (fallback mode in MCP wrapper)")
                        
                        return {
                            "jsonrpc": "2.0",
                            "id": request.get("id"),
                            "result": {
                                "content": [{
                                    "type": "text",
                                    "text": answer
                                }]
                            }
                        }
                except Exception as e:
                    logger.error(f"Error in code analysis: {e}")
                    return {
                        "jsonrpc": "2.0",
                        "id": request.get("id"),
                        "error": {
                            "code": -32603,
                            "message": f"Error analyzing code: {str(e)}"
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
    logger.info("Starting Code Understanding MCP wrapper on 0.0.0.0:8092")
    uvicorn.run(app, host="0.0.0.0", port=8092)