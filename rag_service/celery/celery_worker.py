#!/usr/bin/env python
import os
import sys

# Add the parent directory to the path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from rag_service.celery_config import celery_app

if __name__ == '__main__':
    celery_app.start()