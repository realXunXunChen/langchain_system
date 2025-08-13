# MOVED: Unsloth must be imported first for optimizations
from unsloth import FastLanguageModel

# FIXED: Use the new, correct import for HuggingFaceEmbeddings
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_community.document_loaders import (
    DirectoryLoader, PyPDFLoader, TextLoader, UnstructuredMarkdownLoader
)
from langchain_community.document_loaders.epub import UnstructuredEPubLoader
from langchain_community.vectorstores import Chroma
from langchain_community.retrievers import BM25Retriever
# ADDED: Utility to clean metadata for ChromaDB
from langchain_community.vectorstores.utils import filter_complex_metadata
from langchain.retrievers import EnsembleRetriever
from langchain_experimental.text_splitter import SemanticChunker
from sentence_transformers import CrossEncoder
from langchain.text_splitter import RecursiveCharacterTextSplitter
from chromadb.config import Settings
import torch
import re
import os
import pickle
import logging

# ADDED: Quiets down the noisy unstructured library logs
logging.getLogger("unstructured").setLevel(logging.WARNING)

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

    def process_documents(self):
        print("Searching for documents in ./knowledge_base...")
        loaders = [
            DirectoryLoader("./knowledge_base", glob="**/*.pdf", loader_cls=PyPDFLoader, silent_errors=True, recursive=True),
            DirectoryLoader("./knowledge_base", glob="**/*.txt", loader_cls=TextLoader, silent_errors=True, recursive=True),
            DirectoryLoader(
                "./knowledge_base", glob="**/*.md", loader_cls=UnstructuredMarkdownLoader,
                loader_kwargs={"mode": "elements"}, silent_errors=True, recursive=True
            ),
            DirectoryLoader(
                "./knowledge_base", glob="**/*.epub", loader_cls=UnstructuredEPubLoader,
                loader_kwargs={"mode": "elements"}, silent_errors=True, recursive=True
            )
        ]

        documents = []
        for loader in loaders:
            try:
                print(f"Loading files with glob: {loader.glob}")
                loaded_docs = loader.load()
                print(f"Found {len(loaded_docs)} documents.")
                documents.extend(loaded_docs)
            except Exception as e:
                print(f"Error loading files with glob '{loader.glob}': {e}")

        if not documents:
            print("Warning: No documents were found or loaded.")
            return []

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
# 2. 混合检索系统 (with persistence for BM25)
# ----------------------
class HybridRetriever:
    def __init__(self, chunks, embed_model):
        chroma_settings = Settings(anonymized_telemetry=False, is_persistent=True)
        self.vector_db = Chroma.from_documents(
            chunks,
            embedding=embed_model,
            persist_directory="./vector_db",
            client_settings=chroma_settings
        )
        
        bm25_path = "./bm25/bm25_retriever.pkl"
        docs_path = "./bm25/bm25_docs.pkl" # Need to save the docs too!

        if os.path.exists(bm25_path) and os.path.exists(docs_path):
            print("Loading BM25 retriever from disk...")
            with open(bm25_path, "rb") as f_retriever, open(docs_path, "rb") as f_docs:
                self.bm25_retriever = pickle.load(f_retriever)
                # The retriever needs to be re-associated with the documents
                self.bm25_retriever.documents = pickle.load(f_docs)
        else:
            print("Creating and saving new BM25 retriever...")
            self.bm25_retriever = BM25Retriever.from_documents(chunks, k=5)
            with open(bm25_path, "wb") as f_retriever, open(docs_path, "wb") as f_docs:
                # We need to save the documents separately from the retriever object itself
                pickle.dump(self.bm25_retriever, f_retriever)
                pickle.dump(chunks, f_docs)

        self.ensemble_retriever = EnsembleRetriever(
            retrievers=[
                self.vector_db.as_retriever(search_kwargs={"k": 5}),
                self.bm25_retriever
            ],
            weights=[0.6, 0.4]
        )
        
        self.reranker = CrossEncoder(
            "./models/bge-reranker-large",
            device="cuda" if torch.cuda.is_available() else "cpu"
        )

    def retrieve(self, query, top_k=3):
        docs = self.ensemble_retriever.invoke(query)
        if not docs:
            return []
        pairs = [[query, doc.page_content] for doc in docs]
        scores = self.reranker.predict(pairs)
        ranked_docs = sorted(zip(docs, scores), key=lambda x: x[1], reverse=True)
        return [doc for doc, _ in ranked_docs[:top_k]]

# ----------------------
# 3. RAG系统集成
# ----------------------
class EnhancedRAG:
    def __init__(self):
        print("Loading embedding model...")
        embed_model = HuggingFaceEmbeddings(
            model_name="./models/BAAIbge-small-zh-v1.5",
            model_kwargs={"device": "cuda"},
            encode_kwargs={"batch_size": 16},
        )
        
        print("Processing documents...")
        processor = SmartDocumentProcessor(embed_model)
        raw_chunks = processor.process_documents()
        
        if not raw_chunks:
            raise ValueError("No documents were processed. Check your `./knowledge_base` directory and file loaders.")

        # FIXED: Filter metadata before sending to Chroma
        print("Filtering complex metadata from chunks...")
        chunks = filter_complex_metadata(raw_chunks)

        print("Initializing retriever...")
        self.retriever = HybridRetriever(chunks, embed_model)
        
        print("Loading fine-tuned language model...")
        self.model, self.tokenizer = FastLanguageModel.from_pretrained(
            "./models/qwen3-14b",
            max_seq_length=4096
        )
        
        torch.manual_seed(666)
        FastLanguageModel.for_inference(self.model)
        print("RAG system ready.")
        
    def generate_prompt(self, question, contexts):
        context_str = "\n\n".join([
            f"[来源：{doc.metadata.get('source', 'N/A')}，类型：{doc.metadata.get('content_type', 'normal')}]\n{doc.page_content}"
            for doc in contexts
        ])
        return f"""你是一个专业助手，请严格根据以下带来源的上下文：
        {context_str}
        
        按步骤思考并回答：{question}
        如果上下文信息不足，请明确指出缺失的信息。最后用中文给出结构化答案。"""

    def ask(self, question):
        contexts = self.retriever.retrieve(question)
        if not contexts:
            return "抱歉，我无法在知识库中找到相关信息来回答您的问题。"

        prompt = self.generate_prompt(question, contexts)
        inputs = self.tokenizer(prompt, return_tensors="pt").to(self.model.device)
        
        prompt_input_ids_length = inputs['input_ids'].shape[1]
        
        generated_ids = self.model.generate(
            **inputs,
            max_new_tokens=2048,
            temperature=0.3,
            top_p=0.9,
            do_sample=True
        )

        response_ids = generated_ids[0][prompt_input_ids_length:]
        response = self.tokenizer.decode(response_ids, skip_special_tokens=True)
        return response

if __name__ == "__main__":
    rag_system = EnhancedRAG()
    question = "请介绍一下系统的工作原理。"
    answer = rag_system.ask(question)
    print("\n" + "="*20)
    print("问题:", question)
    print("回答:", answer)
    print("="*20)