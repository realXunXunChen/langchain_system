from celery import Celery
import os
import sys
import logging

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Add the project root directory to the path
project_root = r'G:\Application\my_script\work\qwen_code'
sys.path.insert(0, project_root)

# Import configuration
try:
    from langchain_system.summarization_service.celery_config import (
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
    logger.info("Celery configuration imported successfully")
except ImportError as e:
    logger.warning(f"Celery configuration import failed: {e}")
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
celery_app = Celery(
    'summarization_service',
    include=['langchain_system.summarization_service.tasks']
)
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

logger.info("Celery app created with tasks to be auto-discovered.")