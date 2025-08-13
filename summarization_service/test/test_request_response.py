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

# Global variables for response handling
response_received = False
response_data = None
expected_correlation_id = None

def get_rabbitmq_connection():
    """Create and return a RabbitMQ connection"""
    credentials = pika.PlainCredentials(RABBITMQ_USERNAME, RABBITMQ_PASSWORD)
    parameters = pika.ConnectionParameters(
        host=RABBITMQ_HOST,
        port=RABBITMQ_PORT,
        credentials=credentials,
        heartbeat=600,
        blocked_connection_timeout=300
    )
    return pika.BlockingConnection(parameters)

def on_response(ch, method, props, body):
    """Callback function for handling responses"""
    global response_received, response_data, expected_correlation_id
    
    print(f"Received response:")
    print(f"  Correlation ID: {props.correlation_id}")
    print(f"  Expected correlation ID: {expected_correlation_id}")
    print(f"  Reply-to: {props.reply_to}")
    print(f"  Body: {body}")
    
    if props.correlation_id == expected_correlation_id:
        response_received = True
        try:
            response_data = json.loads(body)
            print(f"Response parsed successfully: {response_data}")
        except Exception as e:
            print(f"Error parsing response: {e}")
            response_data = body
    else:
        print("Correlation ID mismatch")

def test_request_response():
    """Test request-response cycle"""
    global response_received, response_data, expected_correlation_id
    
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
        expected_correlation_id = str(uuid.uuid4())
        test_data = {
            "request_id": expected_correlation_id,
            "text": "This is a test message for checking the request-response cycle.",
            "model_alias": "qwen-local",
            "timestamp": time.time()
        }
        
        print(f"Sending test message with correlation_id: {expected_correlation_id}")
        print(f"Reply-to queue: {callback_queue}")
        
        channel.basic_publish(
            exchange='',
            routing_key=REQUEST_QUEUE,
            body=json.dumps(test_data, ensure_ascii=False),
            properties=pika.BasicProperties(
                delivery_mode=2,  # Make message persistent
                correlation_id=expected_correlation_id,
                reply_to=callback_queue
            )
        )
        
        print("Waiting for response (up to 30 seconds)...")
        # Wait for response
        start_time = time.time()
        while not response_received and (time.time() - start_time < 30):
            try:
                connection.process_data_events(time_limit=1)
            except Exception as e:
                print(f"Error processing data events: {e}")
        
        if response_received:
            print("SUCCESS: Response received!")
            print(f"Response data: {response_data}")
        else:
            print("FAILED: No response received within timeout period")
        
        # Close connection
        connection.close()
        print("Test completed")
        
    except Exception as e:
        print(f"Error in test: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    test_request_response()