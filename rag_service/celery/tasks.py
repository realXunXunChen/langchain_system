import logging
from celery import current_task
from .celery_config import celery_app
from .main import embeddings, vector_store, BM25_PATH, BM25_DOCS_PATH
from ..shared_logging import setup_logger, log_error
from langchain_community.document_loaders import (
    PyPDFLoader, TextLoader, UnstructuredMarkdownLoader, UnstructuredEPubLoader
)
from langchain_community.document_loaders.epub import UnstructuredEPubLoader
from langchain_community.retrievers import BM25Retriever
import os
import pickle
from pathlib import Path

# Setup logger for Celery tasks
logger = setup_logger("rag_service_tasks")

class SmartDocumentProcessor:
    """This is a simplified version of the processor from main.py"""
    def __init__(self, embed_model):
        self.embed_model = embed_model
        self.logger = setup_logger("document_processor")

    def _detect_content_type(self, text):
        # Simplified version
        return "normal"

    def process_documents(self, documents):
        self.logger.info(f"Processing {len(documents)} documents")
        # Simplified processing for this example
        from langchain.text_splitter import RecursiveCharacterTextSplitter
        splitter = RecursiveCharacterTextSplitter(chunk_size=512, chunk_overlap=128)
        return splitter.split_documents(documents)

@celery_app.task(bind=True)
def process_document_task(self, file_path, filename):
    """
    Celery task to process document asynchronously
    """
    try:
        logger.info(f"Starting document processing task for: {filename}")
        current_task.update_state(state='PROGRESS', meta={'status': 'Loading document...'})
        
        # Load the document based on file extension
        file_extension = os.path.splitext(filename)[1].lower()
        
        if file_extension == '.pdf':
            loader = PyPDFLoader(file_path)
        elif file_extension == '.txt':
            loader = TextLoader(file_path)
        elif file_extension == '.md':
            loader = UnstructuredMarkdownLoader(file_path, mode="elements")
        elif file_extension == '.epub':
            loader = UnstructuredEPubLoader(file_path, mode="elements")
        else:
            from langchain_community.document_loaders import UnstructuredFileLoader
            loader = UnstructuredFileLoader(file_path)
        
        # Try to load the document
        try:
            documents = loader.load()
            logger.info(f"Loaded {len(documents)} documents from {filename}")
        except Exception as load_error:
            logger.warning(f"Failed to load with specialized loader, trying with TextLoader: {load_error}")
            loader = TextLoader(file_path)
            documents = loader.load()
        
        current_task.update_state(state='PROGRESS', meta={'status': 'Processing document...'})
        
        # Process documents with smart chunking
        processor = SmartDocumentProcessor(embeddings)
        docs = processor.process_documents(documents)
        
        current_task.update_state(state='PROGRESS', meta={'status': 'Adding to vector store...'})
        
        # Add documents to the vector store
        logger.info(f"Adding {len(docs)} document chunks to vector store")
        vector_store.add_documents(docs)
        
        # Save the updated vector store
        logger.info("Saving updated vector store")
        vector_store.save_local("faiss_index")
        
        current_task.update_state(state='PROGRESS', meta={'status': 'Updating BM25 retriever...'})
        
        # Update BM25 retriever
        logger.info("Updating BM25 retriever")
        all_docs = vector_store.similarity_search("", k=10000)  # Get all documents
        bm25_retriever = BM25Retriever.from_documents(all_docs, k=min(5, len(all_docs)))
        
        # Save the updated BM25 retriever
        os.makedirs(os.path.dirname(BM25_PATH), exist_ok=True)
        os.makedirs(os.path.dirname(BM25_DOCS_PATH), exist_ok=True)
        with open(BM25_PATH, "wb") as f_retriever, open(BM25_DOCS_PATH, "wb") as f_docs:
            pickle.dump(bm25_retriever, f_retriever)
            pickle.dump(all_docs, f_docs)
        
        # Clean up the temporary file
        os.remove(file_path)
        logger.info(f"Document processing completed for: {filename}")
        
        return {'status': 'Complete', 'message': f"Document '{filename}' processed successfully."}
    except Exception as e:
        logger.error(f"Document processing failed for {filename}: {str(e)}")
        # Clean up the temporary file if it exists
        if os.path.exists(file_path):
            os.remove(file_path)
        return {'status': 'Failed', 'error': str(e)}