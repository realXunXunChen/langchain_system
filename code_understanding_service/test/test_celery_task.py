import sys
import os

# Add the project root to the path
project_root = r'G:\Application\my_script\work\qwen_code'
sys.path.insert(0, project_root)

# Configure stdout to use UTF-8 encoding
sys.stdout.reconfigure(encoding='utf-8')

try:
    # Import the Celery task
    from langchain_system.code_understanding_service.tasks import process_code_analysis
    
    # Test code snippet
    code_snippet = """
def fibonacci(n):
    a, b = 0, 1
    for _ in range(n):
        yield a
        a, b = b, a + b
"""

    question = "What does this Python code do?"
    
    print("Testing Celery task for code analysis...")
    
    # Submit task
    task = process_code_analysis.delay(code_snippet, question)
    
    # Get result (with 30 second timeout)
    result = task.get(timeout=30)
    
    # Check for errors
    if isinstance(result, dict) and result.get("error"):
        print(f"--- TASK ERROR ---")
        print(f"Message: {result.get('message', 'Unknown error')}")
    else:
        print("--- TASK SUCCESS ---")
        print(f"Question: {result.get('question')}")
        print(f"Processing time: {result.get('processing_time', 0):.2f} seconds")
        print(f"Analysis result:\n{result.get('analysis_result', 'No result')}")
        
except ImportError as e:
    print(f"--- IMPORT ERROR ---")
    print(f"Failed to import Celery task: {e}")
except Exception as e:
    print(f"--- FAILED ---")
    print(f"An error occurred: {e}")
    import traceback
    traceback.print_exc()