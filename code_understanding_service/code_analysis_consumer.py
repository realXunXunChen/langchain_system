import sys
import os
import json
import time
import traceback

# Get the directory of the current script
current_dir = os.path.dirname(os.path.abspath(__file__))

try:
    # Import required modules
    from langchain_openai import ChatOpenAI
    from langchain_core.prompts import ChatPromptTemplate
    import pika
    import logging
    
    # Setup logger - save logs to the current directory
    log_file_path = os.path.join(current_dir, 'code_analysis_consumer.log')
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        handlers=[
            logging.FileHandler(log_file_path, encoding='utf-8'),
            logging.StreamHandler(sys.stdout)
        ]
    )
    logger = logging.getLogger("code_analysis_consumer")
    logger.info("Initializing Code Analysis MQ Consumer...")
    logger.info(f"Log file location: {log_file_path}")
    
    # LLM Configuration (similar to code understanding service)
    llm = None
    code_analysis_chain = None
    
    def initialize_langchain_components():
        """Initialize LangChain components lazily to avoid import issues"""
        global llm, code_analysis_chain
        
        if llm is None or code_analysis_chain is None:
            try:
                logger.info("Initializing LangChain components...")
                from langchain_openai import ChatOpenAI
                from langchain_core.prompts import ChatPromptTemplate
                
                # Initialize LLM
                llm = ChatOpenAI(
                    model_name="ms-qwen-coder",
                    openai_api_key="sk-yA0kvtU5_bx34Eyr-B_4Xg",
                    openai_api_base="http://localhost:4000/v1",
                    temperature=0.2,  # Lower temperature for more precise code analysis
                    max_retries=3
                )

                # Define the prompt template for code analysis
                code_prompt = ChatPromptTemplate.from_messages([
                    ("system", "You are an expert code analyst. Your task is to analyze code snippets and answer questions about them accurately and concisely."),
                    ("human", """
                    Please analyze the following code snippet and answer the question about it.
                    Provide a clear and concise explanation.

                    CODE:
                    ```python
                    {code}
                    ```

                    QUESTION: {question}
                    
                    When analyzing the code, please consider:
                    1. What the code does functionally
                    2. Key algorithms or patterns used
                    3. Time/space complexity if relevant
                    4. Potential improvements or issues
                    """)
                ])

                # Create the chain
                from langchain_core.runnables import RunnablePassthrough
                code_analysis_chain = (
                    {"code": lambda x: x["code"], "question": lambda x: x["question"]}
                    | code_prompt
                    | llm
                )
                
                logger.info("LangChain components initialized successfully")
            except Exception as e:
                logger.error(f"Error initializing LangChain components: {e}", exc_info=True)
                raise

    # RabbitMQ Configuration
    RABBITMQ_HOST = "101.132.123.161"
    RABBITMQ_PORT = 5672
    RABBITMQ_USERNAME = "leaves"
    RABBITMQ_PASSWORD = "cxx159144031"
    REQUEST_QUEUE = "code_analysis_requests"
    RESPONSE_QUEUE = "code_analysis_responses"
    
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
    
    class CodeAnalysisConsumer:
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
                
                logger.info("Successfully connected to RabbitMQ as code analysis consumer")
                return True
            except Exception as e:
                logger.error(f"Failed to connect to RabbitMQ as code analysis consumer: {e}")
                return False
        
        def disconnect(self):
            """Close connection to RabbitMQ"""
            try:
                if self.connection and not self.connection.is_closed:
                    self.connection.close()
                    logger.info("Disconnected from RabbitMQ code analysis consumer")
            except Exception as e:
                logger.error(f"Error disconnecting from RabbitMQ: {e}")
        
        def process_code_analysis_request(self, ch, method, props, body):
            """Process a code analysis request from the queue"""
            try:
                # Parse the request
                request_data = json.loads(body)
                request_id = request_data["request_id"]
                code = request_data["code"]
                question = request_data["question"]
                
                logger.info(f"Processing code analysis request {request_id}, code length: {len(code)}, question: {question}")
                logger.info(f"Props: reply_to={props.reply_to}, correlation_id={props.correlation_id}")
                
                # Process the code analysis
                start_time = time.time()
                
                # Initialize LangChain components if not already done
                initialize_langchain_components()
                
                # Invoke the LangChain for code analysis
                response = code_analysis_chain.invoke({
                    "code": code,
                    "question": question
                })
                
                # Get analysis result
                if hasattr(response, 'content'):
                    analysis_result = response.content
                else:
                    # Fallback: try to convert to string
                    analysis_result = str(response)
                
                duration = time.time() - start_time
                logger.info(f"the result of analysis is {analysis_result}")
                
                # Send response back
                response_data = {
                    "request_id": request_id,
                    "code": code,
                    "question": question,
                    "analysis_result": analysis_result,
                    "processing_time": duration,
                    "timestamp": time.time()
                }
                
                # Use reply_to and correlation_id if available, otherwise use default queue
                if props.reply_to and props.correlation_id:
                    response_queue = props.reply_to
                    correlation_id = props.correlation_id
                    logger.info(f"Sending response to reply_to queue: {response_queue} with correlation_id: {correlation_id}")
                else:
                    response_queue = RESPONSE_QUEUE
                    correlation_id = request_id
                    logger.info(f"Sending response to default queue: {response_queue} with request_id: {correlation_id}")
                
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
                    logger.error(f"Response data: {response_data}")
                
                # Acknowledge the message
                ch.basic_ack(delivery_tag=method.delivery_tag)
                
                logger.info(f"Processed code analysis request {request_id} in {duration:.2f} seconds")
            except Exception as e:
                logger.error(f"Error processing code analysis request: {e}", exc_info=True)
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
                        on_message_callback=self.process_code_analysis_request
                    )
                    
                    logger.info("Started consuming code analysis messages. Waiting for requests...")
                    self.channel.start_consuming()
                    break  # Exit loop if consuming started successfully
                    
                except KeyboardInterrupt:
                    logger.info("Stopping code analysis consumer...")
                    try:
                        self.channel.stop_consuming()
                    except Exception as e:
                        logger.error(f"Error stopping consuming: {e}")
                    self.disconnect()
                    break
                except Exception as e:
                    logger.error(f"Error in code analysis consumer: {e}", exc_info=True)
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
        consumer = CodeAnalysisConsumer()
        
        # Connect to RabbitMQ and start consuming
        try:
            if consumer.connect():
                logger.info("Code Analysis MQ consumer started successfully")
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
    print(f"Failed to start Code Analysis MQ consumer: {e}")
    traceback.print_exc()
    sys.exit(1)