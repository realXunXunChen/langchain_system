import sys
import os
import logging

# Configure project root
project_root = r'G:\Application\my_script\work\qwen_code'
sys.path.insert(0, project_root)

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

print("Testing Celery import...")

try:
    print("Trying to import celery_app...")
    from langchain_system.summarization_service.celery_app import celery_app
    print("SUCCESS: celery_app imported successfully")
    print(f"Celery app: {celery_app}")
except Exception as e:
    print(f"ERROR importing celery_app: {e}")
    import traceback
    print(f"Traceback: {traceback.format_exc()}")

try:
    print("Trying to import tasks...")
    from langchain_system.summarization_service import tasks
    print("SUCCESS: tasks imported successfully")
except Exception as e:
    print(f"ERROR importing tasks: {e}")
    import traceback
    print(f"Traceback: {traceback.format_exc()}")

try:
    print("Trying to import process_text_summarization directly...")
    from langchain_system.summarization_service.tasks import process_text_summarization
    print("SUCCESS: process_text_summarization imported successfully")
    print(f"Task: {process_text_summarization}")
except Exception as e:
    print(f"ERROR importing process_text_summarization: {e}")
    import traceback
    print(f"Traceback: {traceback.format_exc()}")