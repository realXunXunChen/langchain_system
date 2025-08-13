import logging
import os
import sys

# Configure project root and logging
project_root = r'G:\Application\my_script\work\qwen_code'
sys.path.insert(0, project_root)

log_file_path = os.path.join(project_root, 'logs', 'code_understanding_service.log')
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

logger = logging.getLogger("code_understanding_service")
logger.info("Initializing Code Understanding service...")

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

# Import Celery components
try:
    from .tasks import process_code_analysis
    CELERY_AVAILABLE = True
    logger.info("Celery is available")
except ImportError as e:
    logger.warning(f"Celery import failed: {e}")
    CELERY_AVAILABLE = False
    celery_app = None
    process_code_analysis = None

app = FastAPI()

# --- Request Body ---
class CodeRequest(BaseModel):
    code: str = Field(description="The code snippet to analyze.")
    question: str = Field(description="The question about the code.")

@app.get("/health")
async def health_check():
    return {"status": "healthy", "service": "code_understanding_service"}

# --- API Endpoint ---
@app.post("/analyze")
async def analyze_code(request: CodeRequest):
    if CELERY_AVAILABLE and process_code_analysis:
        try:
            # Submit task to Celery
            task = process_code_analysis.delay(request.code, request.question)
            
            # Wait for task completion (30 second timeout)
            result = task.get(timeout=30)
            
            # Error handling
            if isinstance(result, dict) and result.get("error"):
                error_msg = result.get("message", "Unknown error")
                raise HTTPException(status_code=500, detail=f"Analysis error: {error_msg}")
            
            # Return analysis result
            analysis_result = result.get("analysis_result", "No result generated")
            return {"answer": analysis_result}
            
        except Exception as e:
            logger.error(f"Celery task error: {e}", exc_info=True)
            raise HTTPException(status_code=500, detail=f"Processing error: {str(e)}")
    else:
        # Fallback synchronous processing (if Celery is not available)
        try:
            logger.warning("Celery not available, using fallback synchronous processing")
            
            # Import LangChain components for fallback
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
            
            # Run the chain
            response = code_analysis_chain.invoke({
                "code": request.code,
                "question": request.question
            })
            
            answer = response.content
            logger.info("Code analysis completed successfully (fallback mode)")
            
            return {"answer": answer}
        except Exception as e:
            logger.error(f"Synchronous processing error: {e}", exc_info=True)
            raise HTTPException(status_code=500, detail=str(e))

if __name__ == "__main__":
    import uvicorn
    logger.info("Starting service on 0.0.0.0:8006")
    uvicorn.run(app, host="0.0.0.0", port=8006)
