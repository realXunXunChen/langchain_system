import logging
import os
import sys
import json
import time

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
import torch
import re
import os
import pickle
import logging
from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from pydantic import BaseModel
import sys
from pathlib import Path

# Add the parent directory to the path to allow imports
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from llm_client import get_completion

# ADDED: Quiets down the noisy unstructured library logs
logging.getLogger("unstructured").setLevel(logging.WARNING)

# Setup logger for this service
logger = setup_logger("rag_service")
logger.info("Initializing RAG service...")

app = FastAPI()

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
    from langchain_core.documents import Document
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
        if re.search(r'def |import |print\(|```', text, re.DOTALL):
            return "code"
        elif re.search(r'\|.+\|', text) and ('-' in text or '%' in text):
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

class QueryRequest(BaseModel):
    question: str

from .tasks import process_document_task

@app.post("/upload")
async def upload_document(file: UploadFile = File(...)):
    start_time = time.time()
    request_data = {
        "endpoint": "/upload",
        "filename": file.filename,
        "content_type": file.content_type
    }
    
    try:
        logger.info(f"Starting document upload: {file.filename}")
        
        # Save the uploaded file temporarily
        temp_file_path = f"./temp_{file.filename}"
        with open(temp_file_path, "wb") as buffer:
            buffer.write(await file.read())
        
        # Start the Celery task for document processing
        task = process_document_task.delay(temp_file_path, file.filename)
        
        response_data = {"message": f"Document '{file.filename}' upload started.", "task_id": task.id}
        duration = time.time() - start_time
        log_request_response(logger, request_data, response_data, duration)
        
        return response_data
    except Exception as e:
        duration = time.time() - start_time
        log_error(logger, e, {"endpoint": "/upload", "filename": file.filename})
        # Clean up the temporary file if it exists
        if 'temp_file_path' in locals() and os.path.exists(temp_file_path):
            os.remove(temp_file_path)
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {"status": "healthy", "service": "rag_service"}
    start_time = time.time()
    request_data = {
        "endpoint": "/task_status",
        "task_id": task_id
    }
    
    try:
        logger.info(f"Checking task status: {task_id}")
        task = process_document_task.AsyncResult(task_id)
        
        if task.state == 'PENDING':
            response_data = {
                'state': task.state,
                'status': 'Task is waiting to be processed'
            }
        elif task.state != 'FAILURE':
            response_data = {
                'state': task.state,
                'status': task.info.get('status', '')
            }
            if 'result' in task.info:
                response_data['result'] = task.info['result']
        else:
            # Task failed
            response_data = {
                'state': task.state,
                'status': str(task.info)
            }
        
        duration = time.time() - start_time
        log_request_response(logger, request_data, response_data, duration)
        
        return response_data
    except Exception as e:
        duration = time.time() - start_time
        log_error(logger, e, {"endpoint": "/task_status", "task_id": task_id})
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/query")
async def query_document(request: QueryRequest):
    start_time = time.time()
    request_data = {
        "endpoint": "/query",
        "question": request.question
    }
    
    try:
        logger.info(f"Processing query: {request.question}")
        
        # Retrieve relevant documents using hybrid retrieval
        retrieved_docs = hybrid_retriever.retrieve(request.question)
        
        context = "\n\n".join([doc.page_content for doc in retrieved_docs])
        
        # Build the prompt
        prompt = f"请根据以下上下文信息回答问题。如果信息不足，请说你不知道。\n\n上下文：\n{context}\n\n问题：{request.question}"
        
        messages = [{"role": "user", "content": prompt}]
        
        # Get completion from LLM
        response = get_completion("ms-qwen-coder", messages)
        answer = response.choices[0].message.content
        
        response_data = {"answer": answer, "source_documents": [doc.metadata for doc in retrieved_docs]}
        duration = time.time() - start_time
        log_request_response(logger, request_data, response_data, duration)
        
        return response_data
    except Exception as e:
        duration = time.time() - start_time
        log_error(logger, e, {"endpoint": "/query", "question": request.question})
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {"status": "healthy", "service": "rag_service"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8002)
