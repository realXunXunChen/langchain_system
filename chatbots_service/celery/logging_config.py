import logging
import os
import sys

# Create logs directory if it doesn't exist
log_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'logs')
os.makedirs(log_dir, exist_ok=True)

# Set up logging to file
log_file = os.path.join(log_dir, 'celery_rabbitmq_integration.log')
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(log_file, encoding='utf-8'),
        logging.StreamHandler(sys.stdout)
    ]
)

# Create logger
logger = logging.getLogger('celery_rabbitmq_integration')
logger.info('Starting Celery and RabbitMQ integration implementation')