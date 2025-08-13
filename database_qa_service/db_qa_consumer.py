import sys
import os
import json
import time
import traceback
import re

# Get the directory of the current script
current_dir = os.path.dirname(os.path.abspath(__file__))

try:
    # Import required modules
    from langchain_community.utilities import SQLDatabase
    from langchain_core.prompts import PromptTemplate
    from langchain_core.runnables import RunnablePassthrough
    from langchain_core.output_parsers import StrOutputParser
    from langchain_openai import ChatOpenAI
    import pika
    import logging
    
    # Setup logger - save logs to the current directory
    log_file_path = os.path.join(current_dir, 'db_qa_consumer.log')
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        handlers=[
            logging.FileHandler(log_file_path, encoding='utf-8'),
            logging.StreamHandler(sys.stdout)
        ]
    )
    logger = logging.getLogger("db_qa_consumer")
    logger.info("Initializing Database QA MQ Consumer...")
    logger.info(f"Log file location: {log_file_path}")
    
    # --- Database Connection ---
    DB_PATH = "G:/Application/my_script/work/qwen_code/langchain_system/sample.db"
    db = SQLDatabase.from_uri(f"sqlite:///{DB_PATH}")
    
    # --- LLM Wrapper for LangChain ---
    llm = ChatOpenAI(
        model_name="ms-qwen-coder",
        openai_api_key="sk-yA0kvtU5_bx34Eyr-B_4Xg",  # Virtual key
        openai_api_base="http://localhost:4000/v1",  # Points to our proxy
        temperature=0  # SQL generation should be deterministic
    )
    
    # --- Prompt Template for SQL Generation ---
    # Made the instruction more direct and forceful.
    sql_prompt_template = """Given the table schema below, write a SQL query that answers the user's question. **Respond with ONLY the SQL query and nothing else.**

Schema: {schema}

Question: {question}
"""
    
    PROMPT = PromptTemplate.from_template(sql_prompt_template)
    
    # --- Chains and Parsers ---
    def extract_sql_from_response(text: str) -> str:
        """Extracts the SQL query from the model's response, handling markdown code blocks."""
        match = re.search(r"```(?:sql)?\n(.*?)```", text, re.DOTALL)
        if match:
            return match.group(1).strip()
        return text.strip()
    
    # 1. SQL Generation Chain
    sql_chain = (
        RunnablePassthrough.assign(schema=lambda x: db.get_table_info())
        | PROMPT
        | llm
        | StrOutputParser()
        | extract_sql_from_response
    )
    
    # 2. Full Query-to-Answer Chain
    qa_chain = (
        RunnablePassthrough.assign(query=sql_chain).assign(
            result=lambda x: db.run(x["query"])
        )
    )
    
    # RabbitMQ Configuration
    RABBITMQ_HOST = "101.132.123.161"
    RABBITMQ_PORT = 5672
    RABBITMQ_USERNAME = "leaves"
    RABBITMQ_PASSWORD = "cxx159144031"
    REQUEST_QUEUE = "db_qa_requests"
    RESPONSE_QUEUE = "db_qa_responses"
    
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
    
    class DatabaseQAConsumer:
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
                
                logger.info("Successfully connected to RabbitMQ as database QA consumer")
                return True
            except Exception as e:
                logger.error(f"Failed to connect to RabbitMQ as database QA consumer: {e}")
                return False
        
        def disconnect(self):
            """Close connection to RabbitMQ"""
            try:
                if self.connection and not self.connection.is_closed:
                    self.connection.close()
                    logger.info("Disconnected from RabbitMQ database QA consumer")
            except Exception as e:
                logger.error(f"Error disconnecting from RabbitMQ: {e}")
        
        def process_db_qa_request(self, ch, method, props, body):
            """Process a database QA request from the queue"""
            try:
                # Parse the request
                request_data = json.loads(body)
                request_id = request_data["request_id"]
                question = request_data["question"]
                
                logger.info(f"Processing database QA request {request_id}, question: {question}")
                logger.info(f"Props: reply_to={props.reply_to}, correlation_id={props.correlation_id}")
                
                # Process the database QA
                start_time = time.time()
                
                # Invoke the full chain
                result = qa_chain.invoke({"question": question})
                
                answer = result["result"]
                generated_sql = result["query"]
                
                duration = time.time() - start_time
                logger.info(f"the result of database QA is answer: {answer}, SQL: {generated_sql}")
                
                # Send response back
                response_data = {
                    "request_id": request_id,
                    "question": question,
                    "answer": answer,
                    "generated_sql": generated_sql,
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
                
                logger.info(f"Processed database QA request {request_id} in {duration:.2f} seconds")
            except Exception as e:
                logger.error(f"Error processing database QA request: {e}", exc_info=True)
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
                        on_message_callback=self.process_db_qa_request
                    )
                    
                    logger.info("Started consuming database QA messages. Waiting for requests...")
                    self.channel.start_consuming()
                    break  # Exit loop if consuming started successfully
                    
                except KeyboardInterrupt:
                    logger.info("Stopping database QA consumer...")
                    try:
                        self.channel.stop_consuming()
                    except Exception as e:
                        logger.error(f"Error stopping consuming: {e}")
                    self.disconnect()
                    break
                except Exception as e:
                    logger.error(f"Error in database QA consumer: {e}", exc_info=True)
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
        consumer = DatabaseQAConsumer()
        
        # Connect to RabbitMQ and start consuming
        try:
            if consumer.connect():
                logger.info("Database QA MQ consumer started successfully")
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
    print(f"Failed to start Database QA MQ consumer: {e}")
    traceback.print_exc()
    sys.exit(1)