from celery import Celery
import sys
# import os

# Add the project root directory to the path
project_root = r'G:\Application\my_script\work\qwen_code'
sys.path.insert(0, project_root)

# Import configuration
try:
    from langchain_system.code_understanding_service.celery_config import (
        CELERY_BROKER_URL, 
        CELERY_RESULT_BACKEND,
        CELERY_TASK_SERIALIZER,
        CELERY_ACCEPT_CONTENT,
        CELERY_RESULT_SERIALIZER,
        CELERY_TIMEZONE,
        CELERY_ENABLE_UTC,
        CELERY_WORKER_PREFETCH_MULTIPLIER,
        CELERY_TASK_ACKS_LATE
    )
except ImportError:
    # Fallback configuration
    CELERY_BROKER_URL = 'pyamqp://leaves:cxx159144031@101.132.123.161:5672//'
    CELERY_RESULT_BACKEND = 'rpc://'
    CELERY_TASK_SERIALIZER = 'json'
    CELERY_ACCEPT_CONTENT = ['json']
    CELERY_RESULT_SERIALIZER = 'json'
    CELERY_TIMEZONE = 'UTC'
    CELERY_ENABLE_UTC = True
    CELERY_WORKER_PREFETCH_MULTIPLIER = 1
    CELERY_TASK_ACKS_LATE = True

# Create the Celery app
celery_app = Celery('code_understanding_service')
celery_app.conf.update(
    broker_url=CELERY_BROKER_URL,
    result_backend=CELERY_RESULT_BACKEND,
    task_serializer=CELERY_TASK_SERIALIZER,
    accept_content=CELERY_ACCEPT_CONTENT,
    result_serializer=CELERY_RESULT_SERIALIZER,
    timezone=CELERY_TIMEZONE,
    enable_utc=CELERY_ENABLE_UTC,
    worker_prefetch_multiplier=CELERY_WORKER_PREFETCH_MULTIPLIER,
    task_acks_late=CELERY_TASK_ACKS_LATE,
)

# Import tasks to register them with the Celery app
# This needs to be done after creating the celery_app to avoid circular imports
try:
    from langchain_system.code_understanding_service import tasks
    print("Tasks imported and registered successfully")
except ImportError as e:
    print(f"Failed to import tasks: {e}")
    import traceback
    traceback.print_exc()