import time
import logging
from langchain_system.summarization_service.celery_app import celery_app
import sys

# Add the project root directory to the path
project_root = r'G:\Application\my_script\work\qwen_code'
sys.path.insert(0, project_root)

from langchain_openai import ChatOpenAI

# Setup logger for this module
logger = logging.getLogger(__name__)

# Initialize LLM (similar to chatbot service)
llm = ChatOpenAI(
    model_name="qwen-local",
    openai_api_key="sk-spYyZNLKiJgI1gi4Ithu0w",
    openai_api_base="http://localhost:4000/v1",
    temperature=0.7,
    max_retries=5,
    request_timeout=30
)

@celery_app.task(bind=True,name='process_text_summarization')
def process_text_summarization(self, text, model_alias="qwen-local"):
    """
    Process a text summarization request
    
    Args:
        text (str): The text to summarize
        model_alias (str): The model to use for summarization
        
    Returns:
        dict: Contains the summary result
    """
    try:
        # Update task state
        self.update_state(
            state='PROGRESS',
            meta={'status': 'Summarizing text'}
        )
        
        logger.info(f"Starting text summarization, text length: {len(text)}")
        start_time = time.time()
        
        # Create prompt
        prompt = f"请用中文总结以下文本内容：{text}"
        
        # Get completion from LLM
        logger.info(f"Calling LLM with model_alias: {model_alias}")
        response = llm.invoke(prompt)
        
        # Extract content safely
        if hasattr(response, 'content'):
            summary = response.content
        else:
            # Fallback: try to convert to string
            summary = str(response)
        
        duration = time.time() - start_time
        logger.info(f"Finished text summarization in {duration:.2f} seconds")
        
        return {
            "text": text,
            "summary": summary,
            "model_alias": model_alias,
            "processing_time": duration
        }
        
    except Exception as e:
        logger.error(f"Error processing text summarization: {e}", exc_info=True)
        return {
            "error": True,
            "message": str(e),
            "text": text,
            "model_alias": model_alias
        }