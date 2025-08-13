import pika
import json
import uuid
import time
from typing import Dict, Any

class RabbitMQManager:
    """RabbitMQ Manager for evaluation service"""
    
    def __init__(self, host: str, port: int, username: str, password: str):
        self.host = host
        self.port = port
        self.username = username
        self.password = password
        self.connection = None
        self.channel = None
        self.callback_queue = None
        self.response = None
        self.correlation_id = None
    
    def connect(self):
        """Establish connection to RabbitMQ"""
        try:
            # Close existing connection if any
            self.disconnect()
            
            credentials = pika.PlainCredentials(self.username, self.password)
            parameters = pika.ConnectionParameters(
                host=self.host,
                port=self.port,
                credentials=credentials,
                heartbeat=600,  # 10 minutes heartbeat
                blocked_connection_timeout=300,  # 5 minutes blocked connection timeout
                connection_attempts=3,
                retry_delay=5
            )
            self.connection = pika.BlockingConnection(parameters)
            self.channel = self.connection.channel()
            
            # Declare queues
            self.channel.queue_declare(queue='evaluation_requests', durable=True)
            self.channel.queue_declare(queue='evaluation_responses', durable=True)
            
            # Create a temporary queue for responses
            result = self.channel.queue_declare(queue='', exclusive=True)
            self.callback_queue = result.method.queue
            
            # Set up consumer for response queue
            self.channel.basic_consume(
                queue=self.callback_queue,
                on_message_callback=self.on_response,
                auto_ack=True
            )
            
            print("Successfully connected to RabbitMQ for evaluation service")
            print(f"Callback queue: {self.callback_queue}")
            return True
        except Exception as e:
            print(f"Failed to connect to RabbitMQ for evaluation service: {e}")
            return False
    
    def disconnect(self):
        """Close connection to RabbitMQ"""
        try:
            if self.connection and not self.connection.is_closed:
                self.connection.close()
                print("Disconnected from RabbitMQ for evaluation service")
        except Exception as e:
            print(f"Error disconnecting from RabbitMQ: {e}")
    
    def reconnect(self):
        """Reconnect to RabbitMQ"""
        try:
            self.disconnect()
            return self.connect()
        except Exception as e:
            print(f"Failed to reconnect to RabbitMQ: {e}")
            return False
    
    def on_response(self, ch, method, props, body):
        """Callback function for handling responses"""
        try:
            print(f"Received response with correlation_id: {props.correlation_id}")
            if self.correlation_id == props.correlation_id:
                self.response = json.loads(body)
                print(f"Matched response for correlation_id: {self.correlation_id}")
                print(f"Response data: {self.response}")
            else:
                print(f"Response correlation_id {props.correlation_id} does not match expected {self.correlation_id}")
        except Exception as e:
            print(f"Error processing response: {e}")
    
    def send_request(self, context: str, prediction: str, question: str) -> str:
        """Send an evaluation request to the queue"""
        try:
            # Check if connection is alive
            if not self.connection or self.connection.is_closed:
                if not self.reconnect():
                    raise Exception("Failed to reconnect to RabbitMQ")
            
            # Generate correlation ID
            self.correlation_id = str(uuid.uuid4())
            
            request_data = {
                "request_id": self.correlation_id,
                "context": context,
                "prediction": prediction,
                "question": question,
                "timestamp": time.time()
            }
            
            print(f"Sending request with correlation_id: {self.correlation_id}")
            print(f"Callback queue: {self.callback_queue}")
            
            self.channel.basic_publish(
                exchange='',
                routing_key='evaluation_requests',
                body=json.dumps(request_data, ensure_ascii=False),
                properties=pika.BasicProperties(
                    delivery_mode=2,  # Make message persistent
                    correlation_id=self.correlation_id,
                    reply_to=self.callback_queue
                )
            )
            
            print(f"Sent evaluation request {request_data['request_id']}")
            return self.correlation_id
        except Exception as e:
            print(f"Failed to send evaluation request: {e}")
            # Try to reconnect and resend
            if self.reconnect():
                try:
                    self.channel.basic_publish(
                        exchange='',
                        routing_key='evaluation_requests',
                        body=json.dumps(request_data, ensure_ascii=False),
                        properties=pika.BasicProperties(
                            delivery_mode=2,  # Make message persistent
                            correlation_id=self.correlation_id,
                            reply_to=self.callback_queue
                        )
                    )
                    print(f"Resent evaluation request {request_data['request_id']} after reconnect")
                    return self.correlation_id
                except Exception as e2:
                    print(f"Failed to resend evaluation request: {e2}")
                    raise e2
            else:
                raise e
    
    def get_response(self, request_id: str, timeout: int = 60) -> Dict[str, Any]:
        """Get response for a specific request ID"""
        try:
            self.response = None
            self.correlation_id = request_id
            
            print(f"Waiting for response with correlation_id: {self.correlation_id}")
            print(f"Callback queue: {self.callback_queue}")
            
            # Check if connection is alive
            if not self.connection or self.connection.is_closed:
                if not self.reconnect():
                    raise Exception("Failed to reconnect to RabbitMQ")
            
            # Wait for response
            start_time = time.time()
            while self.response is None:
                try:
                    self.connection.process_data_events(time_limit=1)
                except Exception as e:
                    print(f"Error processing data events: {e}")
                    if not self.reconnect():
                        raise Exception("Failed to reconnect to RabbitMQ")
                
                if time.time() - start_time > timeout:
                    raise TimeoutError(f"Response timeout after {timeout} seconds")
            
            print(f"Received response for request_id: {request_id}")
            return self.response
        except Exception as e:
            print(f"Failed to get response: {e}")
            raise