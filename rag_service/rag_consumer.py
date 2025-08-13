import sys
import os
import json
import time
import traceback

# Get the directory of the current script
current_dir = os.path.dirname(os.path.abspath(__file__))

try:
    # Import required modules
    import pika
    import logging
    from pydantic import BaseModel
    import torch
    import re
    import pickle
    
    # Add the parent directory to the path to allow imports
    sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    
    # Import shared logging
    from ..shared_logging import setup_logger, log_request_response, log_error
    
    # MOVED: Unsloth must be imported first for optimizations
    from unsloth import FastLanguageModel
    
    # FIXED: Use the new, correct import for HuggingFaceEmbeddings
    from langchain_huggingface import HuggingFaceEmbeddings
    from langchain_community.document_loaders import (
        DirectoryLoader, PyPDFLoader, TextLoader, UnstructuredMarkdownLoader, UnstructuredEPubLoader
    )
    from langchain_community.document_loaders.epub import UnstructuredEPubLoader
    from langchain_community.vectorstores import Chroma, FAISS
    from langchain_community.retrievers import BM25Retriever
    # ADDED: Utility to clean metadata for ChromaDB
    from langchain_community.vectorstores.utils import filter_complex_metadata
    from langchain.retrievers import EnsembleRetriever
    from langchain_experimental.text_splitter import SemanticChunker
    from sentence_transformers import CrossEncoder
    from langchain.text_splitter import RecursiveCharacterTextSplitter
    from langchain_core.documents import Document
    
    # Setup logger - save logs to the current directory
    log_file_path = os.path.join(current_dir, 'rag_consumer.log')
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        handlers=[
            logging.FileHandler(log_file_path, encoding='utf-8'),
            logging.StreamHandler(sys.stdout)
        ]
    )
    logger = logging.getLogger("rag_consumer")
    logger.info("Initializing RAG MQ Consumer...")
    logger.info(f"Log file location: {log_file_path}")
    
    # ADDED: Quiets down the noisy unstructured library logs
    logging.getLogger("unstructured").setLevel(logging.WARNING)
    
    # --- Globals ---
    VECTOR_STORE_PATH = "faiss_index"
    EMBEDDING_MODEL_PATH = "G:/Application/my_script/work/qwen_code/langchain_system/models/embedding/BAAIbge-small-zh-v1.5"
    BM25_PATH = "G:/Application/my_script/work/qwen_code/langchain_system/rag_service/bm25/bm25_retriever.pkl"
    BM25_DOCS_PATH = "G:/Application/my_script/work/qwen_code/langchain_system/rag_service/bm25/bm25_docs.pkl"
    RERANKER_MODEL_PATH = "G:/Application/my_script/work/qwen_code/langchain_system/models/reranker/bge-reranker-large"
    
    # Ensure directories exist
    os.makedirs(os.path.dirname(BM25_PATH), exist_ok=True)
    os.makedirs(os.path.dirname(BM25_DOCS_PATH), exist_ok=True)
    
    # Load the embedding model
    print("Loading embedding model...")
    embeddings = HuggingFaceEmbeddings(model_name=EMBEDDING_MODEL_PATH)
    print("Embedding model loaded.")
    
    # Load or initialize the vector store
    if os.path.exists(VECTOR_STORE_PATH):
        print("Loading existing vector store...")
        vector_store = FAISS.load_local(VECTOR_STORE_PATH, embeddings, allow_dangerous_deserialization=True)
        print("Vector store loaded.")
    else:
        print("Initializing new vector store...")
        # We need to initialize it with some dummy data
        vector_store = FAISS.from_texts(["init"], embeddings)
        print("Vector store initialized.")
    
    # Load BM25 retriever if exists, otherwise create a new one
    if os.path.exists(BM25_PATH) and os.path.exists(BM25_DOCS_PATH):
        print("Loading existing BM25 retriever...")
        with open(BM25_PATH, "rb") as f_retriever, open(BM25_DOCS_PATH, "rb") as f_docs:
            bm25_retriever = pickle.load(f_retriever)
            bm25_retriever.documents = pickle.load(f_docs)
        print("BM25 retriever loaded.")
    else:
        print("Initializing new BM25 retriever...")
        # Create a dummy document to initialize BM25 retriever
        dummy_doc = Document(page_content="初始化文档", metadata={})
        bm25_retriever = BM25Retriever.from_documents([dummy_doc], k=5)
        # Clear the dummy document after initialization
        bm25_retriever.docs = []
        print("BM25 retriever initialized.")
    
    # Load reranker model
    print("Loading reranker model...")
    reranker = CrossEncoder(
        RERANKER_MODEL_PATH,
        device="cuda" if torch.cuda.is_available() else "cpu"
    )
    print("Reranker model loaded.")
    
    # ----------------------
    # 1. 智能分块预处理
    # ----------------------
    class SmartDocumentProcessor:
        def __init__(self, embed_model):
            self.embed_model = embed_model
    
        def _detect_content_type(self, text):
            if re.search(r'def |import |print\\(|```', text, re.DOTALL):
                return "code"
            elif re.search(r'\\|.+\\|', text) and ('-' in text or '%' in text):
                return "table"
            return "normal"
    
        def process_documents(self, documents):
            print(f"\nTotal documents loaded: {len(documents)}. Starting chunking process...")
            chunker = SemanticChunker(
                embeddings=self.embed_model,
                breakpoint_threshold_amount=82,
                add_start_index=True
            )
            base_chunks = chunker.split_documents(documents)
    
            final_chunks = []
            for chunk in base_chunks:
                content_type = self._detect_content_type(chunk.page_content)
                chunk.metadata['content_type'] = content_type
                splitter = RecursiveCharacterTextSplitter(chunk_size=512, chunk_overlap=128)
                final_chunks.extend(splitter.split_documents([chunk]))
            
            print(f"Total chunks created: {len(final_chunks)}")
            return final_chunks
    
    # ----------------------
    # 2. 混合检索系统
    # ----------------------
    class HybridRetriever:
        def __init__(self, vector_store, bm25_retriever):
            self.vector_store = vector_store
            self.bm25_retriever = bm25_retriever
            self.ensemble_retriever = EnsembleRetriever(
                retrievers=[
                    self.vector_store.as_retriever(search_kwargs={"k": 5}),
                    self.bm25_retriever
                ],
                weights=[0.6, 0.4]
            )
    
        def retrieve(self, query, top_k=3):
            docs = self.ensemble_retriever.invoke(query)
            if not docs:
                return []
            pairs = [[query, doc.page_content] for doc in docs]
            scores = reranker.predict(pairs)
            ranked_docs = sorted(zip(docs, scores), key=lambda x: x[1], reverse=True)
            return [doc for doc, _ in ranked_docs[:top_k]]
    
    # Initialize hybrid retriever
    hybrid_retriever = HybridRetriever(vector_store, bm25_retriever)
    
    # Import LLM client
    sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    from llm_client import get_completion
    
    # RabbitMQ Configuration
    RABBITMQ_HOST = "101.132.123.161"
    RABBITMQ_PORT = 5672
    RABBITMQ_USERNAME = "leaves"
    RABBITMQ_PASSWORD = "cxx159144031"
    REQUEST_QUEUE = "rag_requests"
    RESPONSE_QUEUE = "rag_responses"
    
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
    
    class RAGConsumer:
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
                
                logger.info("Successfully connected to RabbitMQ as RAG consumer")
                return True
            except Exception as e:
                logger.error(f"Failed to connect to RabbitMQ as RAG consumer: {e}")
                return False
        
        def disconnect(self):
            """Close connection to RabbitMQ"""
            try:
                if self.connection and not self.connection.is_closed:
                    self.connection.close()
                    logger.info("Disconnected from RabbitMQ RAG consumer")
            except Exception as e:
                logger.error(f"Error disconnecting from RabbitMQ: {e}")
        
        def process_rag_request(self, ch, method, props, body):
            """Process a RAG request from the queue"""
            try:
                # Parse the request
                request_data = json.loads(body)
                request_id = request_data["request_id"]
                question = request_data["question"]
                
                logger.info(f"Processing RAG request {request_id}, question: {question}")
                logger.info(f"Props: reply_to={props.reply_to}, correlation_id={props.correlation_id}")
                
                # Process the RAG query
                start_time = time.time()
                
                # Retrieve relevant documents using hybrid retrieval
                retrieved_docs = hybrid_retriever.retrieve(question)
                
                context = "\n\n".join([doc.page_content for doc in retrieved_docs])
                
                # Build the prompt
                prompt = f"请根据以下上下文信息回答问题。如果信息不足，请说你不知道。\n\n上下文：\n{context}\n\n问题：{question}"
                
                messages = [{"role": "user", "content": prompt}]
                
                # Get completion from LLM
                response = get_completion("ms-qwen-coder", messages)
                answer = response.choices[0].message.content
                
                duration = time.time() - start_time
                logger.info(f"the result of RAG query is answer: {answer[:100]}...")
                
                # Send response back
                response_data = {
                    "request_id": request_id,
                    "question": question,
                    "answer": answer,
                    "source_documents": [doc.metadata for doc in retrieved_docs],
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
                
                logger.info(f"Processed RAG request {request_id} in {duration:.2f} seconds")
            except Exception as e:
                logger.error(f"Error processing RAG request: {e}", exc_info=True)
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
                        on_message_callback=self.process_rag_request
                    )
                    
                    logger.info("Started consuming RAG messages. Waiting for requests...")
                    self.channel.start_consuming()
                    break  # Exit loop if consuming started successfully
                    
                except KeyboardInterrupt:
                    logger.info("Stopping RAG consumer...")
                    try:
                        self.channel.stop_consuming()
                    except Exception as e:
                        logger.error(f"Error stopping consuming: {e}")
                    self.disconnect()
                    break
                except Exception as e:
                    logger.error(f"Error in RAG consumer: {e}", exc_info=True)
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
        consumer = RAGConsumer()
        
        # Connect to RabbitMQ and start consuming
        try:
            if consumer.connect():
                logger.info("RAG MQ consumer started successfully")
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
    print(f"Failed to start RAG MQ consumer: {e}")
    traceback.print_exc()
    sys.exit(1)