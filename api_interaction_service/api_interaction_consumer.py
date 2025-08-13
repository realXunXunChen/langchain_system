import sys
import os
import json
import time
import traceback
import logging

# Get the directory of the current script
current_dir = os.path.dirname(os.path.abspath(__file__))

try:
    # Import required modules
    import pika
    import requests
    from pydantic import BaseModel
    from langchain.agents import AgentExecutor, create_openai_tools_agent
    from langchain_core.prompts import ChatPromptTemplate
    from langchain_community.agent_toolkits.openapi.spec import reduce_openapi_spec
    from langchain.tools import tool  # Import the tool decorator
    from langchain_openai import ChatOpenAI
    from time import time as current_time
    
    # Add the parent directory to the path to allow imports
    sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    
    # Setup logger - save logs to the current directory
    log_file_path = os.path.join(current_dir, 'api_interaction_consumer.log')
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        handlers=[
            logging.FileHandler(log_file_path, encoding='utf-8'),
            logging.StreamHandler(sys.stdout)
        ]
    )
    logger = logging.getLogger("api_interaction_consumer")
    logger.info("Initializing API Interaction MQ Consumer...")
    logger.info(f"Log file location: {log_file_path}")
    
    # --- Logging Setup ---
    logging.getLogger(__name__).setLevel(logging.INFO)
    logger = logging.getLogger(__name__)
    
    # --- Rate Limiting Variables ---
    last_request_time = {}
    min_request_interval = 1.0  # Minimum time between requests in seconds
    
    # --- LLM Wrapper for LangChain ---
    llm = ChatOpenAI(
        model_name="ms-qwen-coder",
        openai_api_key="sk-yA0kvtU5_bx34Eyr-B_4Xg",  # Virtual key
        openai_api_base="http://localhost:4000/v1",  # Points to our proxy
        temperature=0
    )
    
    # --- Custom Requests Tools ---
    @tool
    def get_request(url: str, params: str = "{}") -> str:
        """Sends a GET request to the specified URL with optional parameters (as a JSON string) and returns the response text."""
        try:
            # Rate limiting
            current_time_val = current_time()
            if url in last_request_time and current_time_val - last_request_time[url] < min_request_interval:
                sleep_time = min_request_interval - (current_time_val - last_request_time[url])
                logger.info(f"Rate limiting: sleeping for {sleep_time:.2f} seconds")
                import time
                time.sleep(sleep_time)
            
            parsed_params = json.loads(params) if isinstance(params, str) else params
            logger.info(f"Making GET request to {url} with params: {parsed_params}")
            response = requests.get(url, params=parsed_params, timeout=30)
            response.raise_for_status()
            last_request_time[url] = current_time()
            return response.text
        except Exception as e:
            logger.error(f"Error during GET request to {url}: {e}")
            return f"Error during GET request: {e}"
    
    @tool
    def post_request(url: str, data: str = "{}", json_data: str = "{}") -> str:
        """Sends a POST request to the specified URL with optional data (as a JSON string) or JSON data (as a JSON string) and returns the response text."""
        try:
            # Rate limiting
            current_time_val = current_time()
            if url in last_request_time and current_time_val - last_request_time[url] < min_request_interval:
                sleep_time = min_request_interval - (current_time_val - last_request_time[url])
                logger.info(f"Rate limiting: sleeping for {sleep_time:.2f} seconds")
                import time
                time.sleep(sleep_time)
            
            parsed_data = json.loads(data) if isinstance(data, str) else data
            parsed_json_data = json.loads(json_data) if isinstance(json_data, str) else json_data
            logger.info(f"Making POST request to {url} with data: {parsed_data} and json_data: {parsed_json_data}")
            response = requests.post(url, data=parsed_data, json=parsed_json_data, timeout=30)
            response.raise_for_status()
            last_request_time[url] = current_time()
            return response.text
        except Exception as e:
            logger.error(f"Error during POST request to {url}: {e}")
            return f"Error during POST request: {e}"
    
    @tool
    def put_request(url: str, data: str = "{}", json_data: str = "{}") -> str:
        """Sends a PUT request to the specified URL with optional data (as a JSON string) or JSON data (as a JSON string) and returns the response text."""
        try:
            # Rate limiting
            current_time_val = current_time()
            if url in last_request_time and current_time_val - last_request_time[url] < min_request_interval:
                sleep_time = min_request_interval - (current_time_val - last_request_time[url])
                logger.info(f"Rate limiting: sleeping for {sleep_time:.2f} seconds")
                import time
                time.sleep(sleep_time)
            
            parsed_data = json.loads(data) if isinstance(data, str) else data
            parsed_json_data = json.loads(json_data) if isinstance(json_data, str) else json_data
            logger.info(f"Making PUT request to {url} with data: {parsed_data} and json_data: {parsed_json_data}")
            response = requests.put(url, data=parsed_data, json=parsed_json_data, timeout=30)
            response.raise_for_status()
            last_request_time[url] = current_time()
            return response.text
        except Exception as e:
            logger.error(f"Error during PUT request to {url}: {e}")
            return f"Error during PUT request: {e}"
    
    @tool
    def delete_request(url: str) -> str:
        """Sends a DELETE request to the specified URL and returns the response text."""
        try:
            # Rate limiting
            current_time_val = current_time()
            if url in last_request_time and current_time_val - last_request_time[url] < min_request_interval:
                sleep_time = min_request_interval - (current_time_val - last_request_time[url])
                logger.info(f"Rate limiting: sleeping for {sleep_time:.2f} seconds")
                import time
                time.sleep(sleep_time)
            
            logger.info(f"Making DELETE request to {url}")
            response = requests.delete(url, timeout=30)
            response.raise_for_status()
            last_request_time[url] = current_time()
            return response.text
        except Exception as e:
            logger.error(f"Error during DELETE request to {url}: {e}")
            return f"Error during DELETE request: {e}"
    
    # --- Load OpenAPI Specs (for context, not direct tool creation) ---
    # Using a public weather API as an example
    api_specs = {
        "weatherapi": "https://www.weatherapi.com/docs/weather.json",
        "restcountries": "https://restcountries.com/v3.1/all?fields=name,capital,population"
    }
    
    api_spec_texts = {}
    
    for api_name, spec_url in api_specs.items():
        try:
            logger.info(f"Loading OpenAPI spec from {spec_url}")
            response = requests.get(spec_url, timeout=30)
            response.raise_for_status()
            raw_spec = response.json()
            api_spec_texts[api_name] = reduce_openapi_spec(raw_spec).to_text()  # Convert to text for prompt
        except Exception as e:
            logger.error(f"Failed to load or parse OpenAPI spec from {spec_url}: {e}")
            api_spec_texts[api_name] = f"No OpenAPI specification loaded for {api_name}."
    
    # Combine all specs
    combined_spec_text = "\n\n".join([f"{name} API Specification:\n{spec}" for name, spec in api_spec_texts.items()])
    
    # --- API Agent ---
    # Provide the custom tools to the agent
    api_tools = [
        get_request,
        post_request,
        put_request,
        delete_request
    ]
    
    prompt = ChatPromptTemplate.from_messages([
        ("system", f"You are an agent that can interact with APIs. Use the provided tools to answer questions. The API specifications are as follows: {combined_spec_text}"),
        ("user", "{input}"),
        ("placeholder", "{agent_scratchpad}"),
    ])
    
    agent = create_openai_tools_agent(llm, api_tools, prompt)
    api_agent_executor = AgentExecutor(agent=agent, tools=api_tools, verbose=True, handle_parsing_errors=True)
    
    # RabbitMQ Configuration
    RABBITMQ_HOST = "101.132.123.161"
    RABBITMQ_PORT = 5672
    RABBITMQ_USERNAME = "leaves"
    RABBITMQ_PASSWORD = "cxx159144031"
    REQUEST_QUEUE = "api_interaction_requests"
    RESPONSE_QUEUE = "api_interaction_responses"
    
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
    
    class APIInteractionConsumer:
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
                
                logger.info("Successfully connected to RabbitMQ as API interaction consumer")
                return True
            except Exception as e:
                logger.error(f"Failed to connect to RabbitMQ as API interaction consumer: {e}")
                return False
        
        def disconnect(self):
            """Close connection to RabbitMQ"""
            try:
                if self.connection and not self.connection.is_closed:
                    self.connection.close()
                    logger.info("Disconnected from RabbitMQ API interaction consumer")
            except Exception as e:
                logger.error(f"Error disconnecting from RabbitMQ: {e}")
        
        def process_api_interaction_request(self, ch, method, props, body):
            """Process an API interaction request from the queue"""
            try:
                # Parse the request
                request_data = json.loads(body)
                request_id = request_data["request_id"]
                query = request_data["query"]
                
                logger.info(f"Processing API interaction request {request_id}, query: {query}")
                logger.info(f"Props: reply_to={props.reply_to}, correlation_id={props.correlation_id}")
                
                # Process the API interaction
                start_time = time.time()
                
                if not api_agent_executor:
                    raise Exception("API Agent not initialized. Check OpenAPI spec loading.")
                
                try:
                    response = api_agent_executor.invoke({"input": query})
                    answer = response.get("output")
                except Exception as e:
                    logger.error(f"API interaction failed: {e}")
                    raise Exception(f"API interaction failed: {str(e)}")
                
                duration = time.time() - start_time
                logger.info(f"the result of API interaction is answer: {answer[:100]}...")
                
                # Send response back
                response_data = {
                    "request_id": request_id,
                    "query": query,
                    "answer": answer,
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
                
                logger.info(f"Processed API interaction request {request_id} in {duration:.2f} seconds")
            except Exception as e:
                logger.error(f"Error processing API interaction request: {e}", exc_info=True)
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
                        on_message_callback=self.process_api_interaction_request
                    )
                    
                    logger.info("Started consuming API interaction messages. Waiting for requests...")
                    self.channel.start_consuming()
                    break  # Exit loop if consuming started successfully
                    
                except KeyboardInterrupt:
                    logger.info("Stopping API interaction consumer...")
                    try:
                        self.channel.stop_consuming()
                    except Exception as e:
                        logger.error(f"Error stopping consuming: {e}")
                    self.disconnect()
                    break
                except Exception as e:
                    logger.error(f"Error in API interaction consumer: {e}", exc_info=True)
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
        consumer = APIInteractionConsumer()
        
        # Connect to RabbitMQ and start consuming
        try:
            if consumer.connect():
                logger.info("API Interaction MQ consumer started successfully")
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
    print(f"Failed to start API Interaction MQ consumer: {e}")
    traceback.print_exc()
    sys.exit(1)