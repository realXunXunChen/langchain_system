import sys
import os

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

def get_rabbitmq_connection():
    """Create and return a RabbitMQ connection"""
    credentials = pika.PlainCredentials(RABBITMQ_USERNAME, RABBITMQ_PASSWORD)
    parameters = pika.ConnectionParameters(
        host=RABBITMQ_HOST,
        port=RABBITMQ_PORT,
        credentials=credentials
    )
    return pika.BlockingConnection(parameters)

def check_queues():
    """Check the status of queues"""
    try:
        # Connect to RabbitMQ
        print("Connecting to RabbitMQ...")
        connection = get_rabbitmq_connection()
        channel = connection.channel()
        
        # Check if queues exist and get their status
        queues_to_check = ['summarization_requests', 'summarization_responses', 'chatbot_requests', 'chatbot_responses']
        
        for queue_name in queues_to_check:
            try:
                # Declare the queue passively (just check if it exists)
                result = channel.queue_declare(queue=queue_name, passive=True)
                print(f"Queue '{queue_name}':")
                print(f"  Message count: {result.method.message_count}")
                print(f"  Consumer count: {result.method.consumer_count}")
            except pika.exceptions.ChannelClosedByBroker as e:
                print(f"Queue '{queue_name}' does not exist or is not accessible: {e}")
                # Reopen channel as it was closed
                channel = connection.channel()
        
        # Close connection
        connection.close()
        print("Queue check completed")
        
    except Exception as e:
        print(f"Error checking queues: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    check_queues()