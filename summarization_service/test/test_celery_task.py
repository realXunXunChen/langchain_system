import sys
import os

# Add the project root to the path
project_root = r'G:\Application\my_script\work\qwen_code'
sys.path.insert(0, project_root)

# Configure stdout to use UTF-8 encoding
sys.stdout.reconfigure(encoding='utf-8')

try:
    # Import the Celery task
    from langchain_system.summarization_service.tasks import process_text_summarization
    
    # Test text
    test_text = """
    人工智能（Artificial Intelligence，AI）是计算机科学的一个分支，它企图了解智能的实质，
    并生产出一种新的能以人类智能相似的方式做出反应的智能机器。该领域的研究包括机器人、
    语言识别、图像识别、自然语言处理和专家系统等。人工智能从诞生以来，理论和技术日益成熟，
    应用领域也不断扩大，可以设想，未来人工智能带来的科技产品，将会是人类智慧的"容器"。
    """
    
    print("Testing Celery task for text summarization...")
    
    # Submit task
    task = process_text_summarization.delay(test_text, "ms-qwen-coder")
    
    # Get result (with 30 second timeout)
    result = task.get(timeout=30)
    
    # Check for errors
    if isinstance(result, dict) and result.get("error"):
        print(f"--- TASK ERROR ---")
        print(f"Message: {result.get('message', 'Unknown error')}")
    else:
        print("--- TASK SUCCESS ---")
        print(f"Text length: {len(result.get('text', ''))}")
        print(f"Processing time: {result.get('processing_time', 0):.2f} seconds")
        print(f"Summary:\n{result.get('summary', 'No summary')}")
        
except ImportError as e:
    print(f"--- IMPORT ERROR ---")
    print(f"Failed to import Celery task: {e}")
except Exception as e:
    print(f"--- FAILED ---")
    print(f"An error occurred: {e}")
    import traceback
    traceback.print_exc()