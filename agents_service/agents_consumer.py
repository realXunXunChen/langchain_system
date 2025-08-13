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
    from langchain_openai import ChatOpenAI
    from langchain.tools import tool
    from langchain.memory import ConversationBufferMemory
    
    # Add the parent directory to the path to allow imports
    sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    
    # Setup logger - save logs to the current directory
    log_file_path = os.path.join(current_dir, 'agents_consumer.log')
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        handlers=[
            logging.FileHandler(log_file_path, encoding='utf-8'),
            logging.StreamHandler(sys.stdout)
        ]
    )
    logger = logging.getLogger("agents_consumer")
    logger.info("Initializing Agents MQ Consumer...")
    logger.info(f"Log file location: {log_file_path}")
    
    # --- LLM Wrapper for LangChain ---
    llm = ChatOpenAI(
        model_name="ms-qwen-coder",
        openai_api_key="sk-yA0kvtU5_bx34Eyr-B_4Xg",  # Virtual key
        openai_api_base="http://localhost:4000/v1",  # Points to our proxy
        temperature=0
    )
    
    # --- Memory Management ---
    # Global memory store for conversation history (in production, use a proper database)
    conversation_memories = {}
    
    # --- Define Tools (Wrapping our existing services) ---
    @tool
    def summarize_text(text: str) -> str:
        """Summarize a given text. Input should be the text to summarize."""
        try:
            logger.info(f"Calling summarize_text with text: {text[:100]}...")
            response = requests.post("http://localhost:8001/summarize", json={"text": text})
            response.raise_for_status()
            return response.json()["summary"]
        except Exception as e:
            logger.error(f"Error summarizing text: {e}")
            return f"Error summarizing text: {e}"
    
    @tool
    def query_document_rag(question: str) -> str:
        """Answer questions based on uploaded documents. Input should be the question to ask."""
        try:
            logger.info(f"Calling query_document_rag with question: {question}")
            response = requests.post("http://localhost:8002/query", json={"question": question})
            response.raise_for_status()
            return response.json()["answer"]
        except Exception as e:
            logger.error(f"Error querying document: {e}")
            return f"Error querying document: {e}"
    
    @tool
    def extract_information(text: str) -> str:
        """Extract structured information (like names and ages) from text. Input should be the text to extract from."""
        try:
            logger.info(f"Calling extract_information with text: {text[:100]}...")
            # Note: This tool assumes a predefined schema in the extraction service.
            # For a more general agent, the schema would also need to be passed.
            response = requests.post("http://localhost:8003/extract", json={"text": text})
            response.raise_for_status()
            return json.dumps(response.json()["extracted_data"])
        except Exception as e:
            logger.error(f"Error extracting information: {e}")
            return f"Error extracting information: {e}"
    
    @tool
    def evaluate_faithfulness(context: str, prediction: str, question: str) -> str:
        """Evaluate if a prediction is faithful to a given context. Returns a score and reasoning."""
        try:
            logger.info(f"Calling evaluate_faithfulness with question: {question[:100]}...")
            response = requests.post("http://localhost:8004/evaluate/faithfulness", json={
                "context": context,
                "prediction": prediction,
                "question": question
            })
            response.raise_for_status()
            return json.dumps(response.json()["evaluation_result"])
        except Exception as e:
            logger.error(f"Error evaluating faithfulness: {e}")
            return f"Error evaluating faithfulness: {e}"
    
    @tool
    def query_database_sql(question: str) -> str:
        """Answer questions by querying a database using SQL. Input should be the natural language question."""
        try:
            logger.info(f"Calling query_database_sql with question: {question}")
            response = requests.post("http://localhost:8005/query", json={"question": question})
            response.raise_for_status()
            return response.json()["answer"]
        except Exception as e:
            logger.error(f"Error querying database: {e}")
            return f"Error querying database: {e}"
    
    @tool
    def analyze_code(code: str, question: str) -> str:
        """Analyze a code snippet and answer questions about it. Input should be the code and the question."""
        try:
            logger.info(f"Calling analyze_code with question: {question[:100]}...")
            response = requests.post("http://localhost:8006/analyze", json={
                "code": code,
                "question": question
            })
            response.raise_for_status()
            return response.json()["answer"]
        except Exception as e:
            logger.error(f"Error analyzing code: {e}")
            return f"Error analyzing code: {e}"
    
    @tool
    def interact_with_external_api(query: str) -> str:
        """Interact with external APIs (like weather APIs). Input should be the natural language query for the API."""
        try:
            logger.info(f"Calling interact_with_external_api with query: {query}")
            response = requests.post("http://localhost:8007/interact", json={"query": query})
            response.raise_for_status()
            return response.json()["answer"]
        except Exception as e:
            logger.error(f"Error interacting with API: {e}")
            return f"Error interacting with API: {e}"
    
    # --- Agent Setup ---
    # All tools available to the agent
    agent_tools = [
        summarize_text,
        query_document_rag,
        extract_information,
        evaluate_faithfulness,
        query_database_sql,
        analyze_code,
        interact_with_external_api
    ]
    
    prompt = ChatPromptTemplate.from_messages([
        ("system", "You are a helpful AI assistant with access to various tools. Use them to answer questions and complete tasks. If you need to use multiple tools, you can call them sequentially. Be sure to provide clear and complete responses."),
        ("user", "{input}"),
        ("placeholder", "{agent_scratchpad}"),
    ])
    
    agent = create_openai_tools_agent(llm, agent_tools, prompt)
    agent_executor = AgentExecutor(agent=agent, tools=agent_tools, verbose=True, handle_parsing_errors=True)
    
    # RabbitMQ Configuration
    RABBITMQ_HOST = "101.132.123.161"
    RABBITMQ_PORT = 5672
    RABBITMQ_USERNAME = "leaves"
    RABBITMQ_PASSWORD = "cxx159144031"
    REQUEST_QUEUE = "agents_requests"
    RESPONSE_QUEUE = "agents_responses"
    
    def get_rabbitmq_connection():
        """Create and return a RabbitMQ connection"""
        credentials = pika.PlainCredentials(RABBITMQ_USERNAME, RABBITMQ_USERNAME)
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
    
    class AgentsConsumer:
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
                
                logger.info("Successfully connected to RabbitMQ as agents consumer")
                return True
            except Exception as e:
                logger.error(f"Failed to connect to RabbitMQ as agents consumer: {e}")
                return False
        
        def disconnect(self):
            """Close connection to RabbitMQ"""
            try:
                if self.connection and not self.connection.is_closed:
                    self.connection.close()
                    logger.info("Disconnected from RabbitMQ agents consumer")
            except Exception as e:
                logger.error(f"Error disconnecting from RabbitMQ: {e}")
        
        def process_agents_request(self, ch, method, props, body):
            """Process an agent execution request from the queue"""
            try:
                # Parse the request
                request_data = json.loads(body)
                request_id = request_data["request_id"]
                query = request_data["query"]
                session_id = request_data.get("session_id", "default")
                
                logger.info(f"Processing agent execution request {request_id}, query: {query}")
                logger.info(f"Props: reply_to={props.reply_to}, correlation_id={props.correlation_id}")
                
                # Process the agent execution
                start_time = time.time()
                
                # Get or create memory for this session
                if session_id not in conversation_memories:
                    conversation_memories[session_id] = ConversationBufferMemory(memory_key="chat_history", return_messages=True)
                
                memory = conversation_memories[session_id]
                
                # Add user query to memory
                memory.chat_memory.add_user_message(query)
                
                # Execute agent with memory
                response = agent_executor.invoke({"input": query, "chat_history": memory.chat_memory.messages})
                answer = response.get("output", "No answer provided")
                
                # Add AI response to memory
                memory.chat_memory.add_ai_message(answer)
                
                duration = time.time() - start_time
                logger.info(f"the result of agent execution is answer: {answer[:100]}...")
                
                # Send response back
                response_data = {
                    "request_id": request_id,
                    "query": query,
                    "answer": answer,
                    "session_id": session_id,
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
                
                logger.info(f"Processed agent execution request {request_id} in {duration:.2f} seconds")
            except Exception as e:
                logger.error(f"Error processing agent execution request: {e}", exc_info=True)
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
                        on_message_callback=self.process_agents_request
                    )
                    
                    logger.info("Started consuming agents messages. Waiting for requests...")
                    self.channel.start_consuming()
                    break  # Exit loop if consuming started successfully
                    
                except KeyboardInterrupt:
                    logger.info("Stopping agents consumer...")
                    try:
                        self.channel.stop_consuming()
                    except Exception as e:
                        logger.error(f"Error stopping consuming: {e}")
                    self.disconnect()
                    break
                except Exception as e:
                    logger.error(f"Error in agents consumer: {e}", exc_info=True)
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
        consumer = AgentsConsumer()
        
        # Connect to RabbitMQ and start consuming
        try:
            if consumer.connect():
                logger.info("Agents MQ consumer started successfully")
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
    print(f"Failed to start Agents MQ consumer: {e}")
    traceback.print_exc()
    sys.exit(1)