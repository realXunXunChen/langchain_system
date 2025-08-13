#!/usr/bin/env python
import os
import sys

# Add the project root directory to the path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

# Set the proper environment variables
os.environ.setdefault('PYTHONPATH', os.path.join(os.path.dirname(__file__), '..'))

from rag_service.celery_config import celery_app

if __name__ == '__main__':
    celery_app.start()