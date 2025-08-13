from celery import Celery
import os

# Create the Celery app
celery_app = Celery('rag_service')

# Configure Celery
celery_app.conf.update(
    broker_url='redis://101.132.123.161:6379/1',  # Using database 1 for Celery
    result_backend='redis://101.132.123.161:6379/1',
    task_serializer='json',
    accept_content=['json'],
    result_serializer='json',
    timezone='UTC',
    enable_utc=True,
    worker_prefetch_multiplier=1,
    task_acks_late=True,
)