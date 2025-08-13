import sys
import os
import json
import time
import traceback

# Add the project root directory to the path
project_root = r'G:\Application\my_script\work\qwen_code'
sys.path.insert(0, project_root)

log_file_path = os.path.join(project_root,'langchain_system','chatbots_service','logs', 'chatbot_consumer.log')
os.makedirs(os.path.dirname(log_file_path), exist_ok=True)

try:
    # Import required modules
    import redis
    from typing import Dict
    from langchain_core.messages import HumanMessage, AIMessage
    from langchain_core.runnables.history import RunnableWithMessageHistory
    from langchain_core.chat_history import BaseChatMessageHistory
    from langchain_community.chat_message_histories import ChatMessageHistory
    from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
    from langchain_openai import ChatOpenAI
    import pika
    
    # Setup logger
    import logging
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        handlers=[
            logging.FileHandler(log_file_path, encoding='utf-8'),
            logging.StreamHandler(sys.stdout)
        ]
    )
    logger = logging.getLogger("chatbot_consumer")
    logger.info("Initializing Chatbot MQ Consumer...")
    
    # Redis Configuration
    REDIS_HOST = '101.132.123.161'
    REDIS_PORT = 6379
    REDIS_PASSWORD = 'Cxx159144031'
    REDIS_DB = 0
    
    # Initialize Redis client
    redis_client = redis.Redis(
        host=REDIS_HOST,
        port=REDIS_PORT,
        password=REDIS_PASSWORD,
        db=REDIS_DB,
        decode_responses=True
    )
    
    # Test Redis connection at startup
    try:
        redis_client.ping()
        logger.info("Successfully connected to Redis!")
    except redis.exceptions.ConnectionError as e:
        logger.error(f"ERROR: Could not connect to Redis: {e}")
        sys.exit(1)  # Exit if Redis connection fails
    
    # LLM Configuration
    llm = ChatOpenAI(
        model_name="qwen-local",
        openai_api_key="sk-spYyZNLKiJgI1gi4Ithu0w",
        openai_api_base="http://localhost:4000/v1",
        temperature=0.7,
        max_retries=3
    )
    
    # Message History Store (Redis-backed)
    store: Dict[str, BaseChatMessageHistory] = {}
    
    def get_session_history(session_id: str) -> BaseChatMessageHistory:
        if session_id not in store:
            history_key = f"chat_history:{session_id}"
            if redis_client.exists(history_key):
                messages_data = json.loads(redis_client.get(history_key))
                loaded_messages = [
                    HumanMessage(content=msg["content"]) if msg["role"] == "user"
                    else AIMessage(content=msg["content"])
                    for msg in messages_data
                ]
                store[session_id] = ChatMessageHistory(messages=loaded_messages)
                logger.info(f"Loaded history for {session_id}")
            else:
                store[session_id] = ChatMessageHistory()
                logger.info(f"Created new history for {session_id}")
        return store[session_id]
    
    # Chatbot Chain
    prompt = ChatPromptTemplate.from_messages([
        ("system", "You are a helpful AI assistant."),
        MessagesPlaceholder(variable_name="history"),
        ("human", "{input}"),
    ])
    
    chain = prompt | llm
    
    with_message_history = RunnableWithMessageHistory(
        chain,
        get_session_history,
        input_messages_key="input",
        history_messages_key="history",
    )
    
    # RabbitMQ Configuration
    RABBITMQ_HOST = "101.132.123.161"
    RABBITMQ_PORT = 5672
    RABBITMQ_USERNAME = "leaves"
    RABBITMQ_PASSWORD = "cxx159144031"
    REQUEST_QUEUE = "chatbot_requests"
    RESPONSE_QUEUE = "chatbot_responses"
    
    def get_rabbitmq_connection():
        """Create and return a RabbitMQ connection"""
        credentials = pika.PlainCredentials(RABBITMQ_USERNAME, RABBITMQ_PASSWORD)
        parameters = pika.ConnectionParameters(
            host=RABBITMQ_HOST,
            port=RABBITMQ_PORT,
            credentials=credentials,
            heartbeat=600,  # 10 minutes heartbeat
            blocked_connection_timeout=300,  # 5 minutes blocked connection timeout
            connection_attempts=3,
            retry_delay=5
        )
        return pika.BlockingConnection(parameters)
    
    class ChatbotConsumer:
        def __init__(self):
            self.connection = None
            self.channel = None
        
        def connect(self):
            """Establish connection to RabbitMQ"""
            try:
                self.connection = get_rabbitmq_connection()
                self.channel = self.connection.channel()
                
                # Declare queues
                self.channel.queue_declare(queue=REQUEST_QUEUE, durable=True)
                self.channel.queue_declare(queue=RESPONSE_QUEUE, durable=True)
                
                # Set QoS to process one message at a time
                self.channel.basic_qos(prefetch_count=1)
                
                logger.info("Successfully connected to RabbitMQ as consumer")
                return True
            except Exception as e:
                logger.error(f"Failed to connect to RabbitMQ as consumer: {e}")
                return False
        
        def disconnect(self):
            """Close connection to RabbitMQ"""
            try:
                if self.connection and not self.connection.is_closed:
                    self.connection.close()
                    logger.info("Disconnected from RabbitMQ consumer")
            except Exception as e:
                logger.error(f"Error disconnecting from RabbitMQ: {e}")
        
        def process_chat_request(self, ch, method, props, body):
            """Process a chat request from the queue"""
            try:
                # Parse the request
                request_data = json.loads(body)
                request_id = request_data["request_id"]
                client_id = request_data["client_id"]
                message = request_data["message"]
                
                logger.info(f"Processing chat request {request_id} for client {client_id}")
                
                # Process the message using the chatbot chain
                start_time = time.time()
                response = with_message_history.invoke(
                    {"input": message},
                    config={"configurable": {"session_id": client_id}}
                )
                
                ai_response_content = response.content
                duration = time.time() - start_time
                
                # Save updated history to Redis
                session_history = get_session_history(client_id)
                history_data = [
                    {"role": "user" if isinstance(msg, HumanMessage) else "assistant", 
                     "content": msg.content}
                    for msg in session_history.messages
                ]
                redis_client.set(f"chat_history:{client_id}", json.dumps(history_data, ensure_ascii=False))
                
                # Send response back
                response_data = {
                    "request_id": request_id,
                    "client_id": client_id,
                    "response": ai_response_content,
                    "timestamp": time.time(),
                    "processing_time": duration
                }
                
                # Use reply_to and correlation_id if available, otherwise use default queue
                if props.reply_to and props.correlation_id:
                    response_queue = props.reply_to
                    correlation_id = props.correlation_id
                else:
                    response_queue = RESPONSE_QUEUE
                    correlation_id = request_id
                    
                try:
                    ch.basic_publish(
                        exchange='',
                        routing_key=response_queue,
                        body=json.dumps(response_data, ensure_ascii=False),
                        properties=pika.BasicProperties(
                            delivery_mode=2,  # Make message persistent
                            correlation_id=correlation_id
                        )
                    )
                    logger.info(f"Sent response for request {request_id} to queue {response_queue}")
                except Exception as e:
                    logger.error(f"Failed to send response for request {request_id}: {e}")
                
                # Acknowledge the message
                ch.basic_ack(delivery_tag=method.delivery_tag)
                
                logger.info(f"Processed chat request {request_id} for client {client_id} in {duration:.2f} seconds")
            except Exception as e:
                logger.error(f"Error processing chat request: {e}", exc_info=True)
                try:
                    # Reject the message and put it back in the queue
                    ch.basic_nack(delivery_tag=method.delivery_tag, requeue=True)
                except Exception as nack_e:
                    logger.error(f"Failed to nack message: {nack_e}")
        
        def start_consuming(self):
            """Start consuming messages from queues"""
            retry_count = 0
            max_retries = 5
            
            while retry_count < max_retries:
                try:
                    # Check if connection is still alive
                    if not self.connection or self.connection.is_closed:
                        logger.info("Reconnecting to RabbitMQ...")
                        if not self.connect():
                            retry_count += 1
                            time.sleep(5)
                            continue
                    
                    # Set up consumer
                    self.channel.basic_consume(
                        queue=REQUEST_QUEUE,
                        on_message_callback=self.process_chat_request
                    )
                    
                    logger.info("Started consuming messages. Waiting for requests...")
                    self.channel.start_consuming()
                    break  # Exit loop if consuming started successfully
                    
                except KeyboardInterrupt:
                    logger.info("Stopping consumer...")
                    try:
                        self.channel.stop_consuming()
                    except Exception as e:
                        logger.error(f"Error stopping consuming: {e}")
                    self.disconnect()
                    break
                except Exception as e:
                    logger.error(f"Error in consumer: {e}", exc_info=True)
                    retry_count += 1
                    if retry_count < max_retries:
                        logger.info(f"Retrying in 5 seconds... ({retry_count}/{max_retries})")
                        time.sleep(5)
                        # Try to reconnect
                        try:
                            self.disconnect()
                        except:
                            pass
                        continue
                    else:
                        logger.error("Max retries reached. Exiting.")
                        self.disconnect()
                        raise
    
    def main():
        # Create and start consumer
        consumer = ChatbotConsumer()
        
        # Connect to RabbitMQ and start consuming
        try:
            if consumer.connect():
                logger.info("Chatbot MQ consumer started successfully")
                consumer.start_consuming()
            else:
                logger.error("Failed to connect to RabbitMQ. Exiting.")
                sys.exit(1)
        except Exception as e:
            logger.error(f"Error in MQ consumer: {e}")
            logger.error(traceback.format_exc())
            try:
                consumer.disconnect()
            except:
                pass
            sys.exit(1)
    
    if __name__ == "__main__":
        main()
        
except Exception as e:
    print(f"Failed to start Chatbot MQ consumer: {e}")
    traceback.print_exc()
    sys.exit(1)