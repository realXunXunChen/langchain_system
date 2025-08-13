import sys
import os
import logging

# Configure project root
project_root = r'G:\Application\my_script\work\qwen_code'
sys.path.insert(0, project_root)

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

print("Testing simplified Celery import...")

try:
    print("Trying to import process_text_summarization...")
    from langchain_system.summarization_service.tasks import process_text_summarization
    print("SUCCESS: process_text_summarization imported successfully")
    print(f"Task: {process_text_summarization}")
    print(f"Task name: {process_text_summarization.name}")
except Exception as e:
    print(f"ERROR importing process_text_summarization: {e}")
    import traceback
    print(f"Traceback: {traceback.format_exc()}")