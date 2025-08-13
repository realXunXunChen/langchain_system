import sys
import os
import json
import time
import uuid

# Add the current directory to the path
current_dir = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, current_dir)

try:
    import pika
    print("Pika imported successfully")
except ImportError as e:
    print(f"Failed to import pika: {e}")
    sys.exit(1)

# RabbitMQ Configuration
RABBITMQ_HOST = "101.132.123.161"
RABBITMQ_PORT = 5672
RABBITMQ_USERNAME = "leaves"
RABBITMQ_PASSWORD = "cxx159144031"
REQUEST_QUEUE = "summarization_requests"
RESPONSE_QUEUE = "summarization_responses"

def get_rabbitmq_connection():
    """Create and return a RabbitMQ connection"""
    credentials = pika.PlainCredentials(RABBITMQ_USERNAME, RABBITMQ_PASSWORD)
    parameters = pika.ConnectionParameters(
        host=RABBITMQ_HOST,
        port=RABBITMQ_PORT,
        credentials=credentials
    )
    return pika.BlockingConnection(parameters)

def on_response(ch, method, props, body):
    """Callback function for handling responses"""
    print(f"Received response: {body}")
    print(f"Correlation ID: {props.correlation_id}")

def test_rabbitmq():
    """Test basic RabbitMQ functionality"""
    try:
        # Connect to RabbitMQ
        print("Connecting to RabbitMQ...")
        connection = get_rabbitmq_connection()
        channel = connection.channel()
        
        # Declare queues
        print("Declaring queues...")
        channel.queue_declare(queue=REQUEST_QUEUE, durable=True)
        channel.queue_declare(queue=RESPONSE_QUEUE, durable=True)
        
        # Create a temporary queue for responses
        print("Creating callback queue...")
        result = channel.queue_declare(queue='', exclusive=True)
        callback_queue = result.method.queue
        print(f"Callback queue: {callback_queue}")
        
        # Set up consumer for response queue
        print("Setting up consumer...")
        channel.basic_consume(
            queue=callback_queue,
            on_message_callback=on_response,
            auto_ack=True
        )
        
        # Send a test message
        correlation_id = str(uuid.uuid4())
        test_data = {
            "request_id": correlation_id,
            "text": "This is a test message",
            "model_alias": "qwen-local",
            "timestamp": time.time()
        }
        
        print(f"Sending test message with correlation_id: {correlation_id}")
        channel.basic_publish(
            exchange='',
            routing_key=REQUEST_QUEUE,
            body=json.dumps(test_data),
            properties=pika.BasicProperties(
                correlation_id=correlation_id,
                reply_to=callback_queue
            )
        )
        
        print("Waiting for response...")
        # Wait for response
        start_time = time.time()
        while time.time() - start_time < 10:  # Wait for 10 seconds
            connection.process_data_events(time_limit=1)
        
        # Close connection
        connection.close()
        print("Test completed")
        
    except Exception as e:
        print(f"Error in test: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    test_rabbitmq()