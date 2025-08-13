import sys
import os
import json
import time
import uuid

# Add the current directory to the path
current_dir = os.path.dirname(os.path.abspath(__file__))
parent_dir = os.path.dirname(current_dir)
sys.path.insert(0, parent_dir)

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
responses_received = []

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
    global responses_received
    
    print(f"=== RESPONSE RECEIVED ===")
    print(f"Timestamp: {time.time()}")
    print(f"Correlation ID: {props.correlation_id}")
    print(f"Reply-to: {props.reply_to}")
    print(f"Body length: {len(body)}")
    
    # Try to parse the response
    try:
        response_data = json.loads(body)
        print(f"Response data: {response_data}")
        responses_received.append({
            "correlation_id": props.correlation_id,
            "data": response_data,
            "timestamp": time.time()
        })
    except Exception as e:
        print(f"Error parsing response: {e}")
        responses_received.append({
            "correlation_id": props.correlation_id,
            "raw_data": body,
            "timestamp": time.time()
        })
    
    print("========================")

def detailed_test():
    """Detailed test with extensive logging"""
    global responses_received
    responses_received = []
    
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
        print("Setting up consumer for responses...")
        channel.basic_consume(
            queue=callback_queue,
            on_message_callback=on_response,
            auto_ack=True
        )
        
        # Send multiple test messages
        test_requests = [
            {
                "text": "This is test message 1 for checking the request-response cycle.",
                "model_alias": "qwen-local"
            },
            {
                "text": "This is test message 2 for checking the request-response cycle.",
                "model_alias": "qwen-local"
            }
        ]
        
        correlation_ids = []
        
        for i, test_data in enumerate(test_requests):
            correlation_id = str(uuid.uuid4())
            correlation_ids.append(correlation_id)
            test_data["request_id"] = correlation_id
            test_data["timestamp"] = time.time()
            
            print(f"\n--- SENDING REQUEST {i+1} ---")
            print(f"Correlation ID: {correlation_id}")
            print(f"Reply-to queue: {callback_queue}")
            print(f"Text: {test_data['text']}")
            
            channel.basic_publish(
                exchange='',
                routing_key=REQUEST_QUEUE,
                body=json.dumps(test_data, ensure_ascii=False),
                properties=pika.BasicProperties(
                    delivery_mode=2,  # Make message persistent
                    correlation_id=correlation_id,
                    reply_to=callback_queue
                )
            )
            print(f"Request {i+1} sent successfully")
            print("------------------------")
        
        print(f"\nWaiting for responses (up to 60 seconds)...")
        # Wait for responses
        start_time = time.time()
        while len(responses_received) < len(test_requests) and (time.time() - start_time < 60):
            try:
                connection.process_data_events(time_limit=1)
                if len(responses_received) > 0:
                    print(f"Received {len(responses_received)} of {len(test_requests)} expected responses")
            except Exception as e:
                print(f"Error processing data events: {e}")
        
        print(f"\n=== TEST RESULTS ===")
        print(f"Expected responses: {len(test_requests)}")
        print(f"Actual responses received: {len(responses_received)}")
        
        if len(responses_received) == len(test_requests):
            print("SUCCESS: All responses received!")
            for i, response in enumerate(responses_received):
                print(f"Response {i+1}:")
                print(f"  Correlation ID: {response['correlation_id']}")
                if 'data' in response:
                    print(f"  Summary: {response['data'].get('summary', 'N/A')[:100]}...")
                print(f"  Timestamp: {response['timestamp']}")
        elif len(responses_received) > 0:
            print("PARTIAL SUCCESS: Some responses received")
            for i, response in enumerate(responses_received):
                print(f"Response {i+1}:")
                print(f"  Correlation ID: {response['correlation_id']}")
                if 'data' in response:
                    print(f"  Summary: {response['data'].get('summary', 'N/A')[:100]}...")
                print(f"  Timestamp: {response['timestamp']}")
        else:
            print("FAILED: No responses received within timeout period")
        
        # Check if there are any messages in the default response queue
        print("\nChecking default response queue...")
        try:
            result = channel.queue_declare(queue=RESPONSE_QUEUE, passive=True)
            message_count = result.method.message_count
            consumer_count = result.method.consumer_count
            print(f"Default response queue '{RESPONSE_QUEUE}':")
            print(f"  Message count: {message_count}")
            print(f"  Consumer count: {consumer_count}")
            
            if message_count > 0:
                print("WARNING: There are messages in the default response queue!")
                print("This suggests responses might be going to the wrong queue.")
        except Exception as e:
            print(f"Could not check default response queue: {e}")
        
        # Close connection
        connection.close()
        print("\nTest completed")
        
    except Exception as e:
        print(f"Error in test: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    detailed_test()