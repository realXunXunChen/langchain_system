# import json
import time
import logging
from .celery_app import celery_app

# Setup logger for this module
logger = logging.getLogger(__name__)

# Lazy initialization of LangChain components to avoid import issues in Celery workers
llm = None
code_analysis_chain = None

def initialize_langchain_components():
    """Initialize LangChain components lazily to avoid import issues"""
    global llm, code_analysis_chain
    
    if llm is None or code_analysis_chain is None:
        try:
            logger.info("Initializing LangChain components...")
            from langchain_openai import ChatOpenAI
            from langchain_core.prompts import ChatPromptTemplate
            
            # Initialize LLM
            llm = ChatOpenAI(
                model_name="ms-qwen-coder",
                openai_api_key="sk-yA0kvtU5_bx34Eyr-B_4Xg",
                openai_api_base="http://localhost:4000/v1",
                temperature=0.2,  # Lower temperature for more precise code analysis
                max_retries=5,
                request_timeout=30
            )

            # Define the prompt template for code analysis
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

            # Create the chain
            from langchain_core.runnables import RunnablePassthrough
            code_analysis_chain = (
                {"code": lambda x: x["code"], "question": lambda x: x["question"]}
                | code_prompt
                | llm
            )
            
            logger.info("LangChain components initialized successfully")
        except Exception as e:
            logger.error(f"Error initializing LangChain components: {e}", exc_info=True)
            raise

@celery_app.task(bind=True, name='code_understanding.analyze_code')
def process_code_analysis(self, code, question):
    """
    Process a code analysis request using LangChain
    
    Args:
        code (str): The code snippet to analyze
        question (str): The question about the code
        
    Returns:
        dict: Contains the analysis result
    """
    try:
        # Update task state
        self.update_state(
            state='PROGRESS',
            meta={'status': 'Analyzing code'}
        )
        
        logger.info(f"Starting code analysis for question: {question}")
        start_time = time.time()
        
        # Initialize LangChain components if not already done
        initialize_langchain_components()
        
        # Invoke the LangChain for code analysis
        response = code_analysis_chain.invoke({
            "code": code,
            "question": question
        })
        
        # Get analysis result
        analysis_result = response.content
        
        duration = time.time() - start_time
        logger.info(f"Finished code analysis in {duration:.2f} seconds")
        
        return {
            "code": code,
            "question": question,
            "analysis_result": analysis_result,
            "processing_time": duration
        }
        
    except Exception as e:
        logger.error(f"Error processing code analysis: {e}", exc_info=True)
        return {
            "error": True,
            "message": str(e),
            "code": code,
            "question": question
        }