from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
import sys
import os
import requests
import json
import logging

# Add the parent directory to the path to allow imports
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from langchain.agents import AgentExecutor, create_openai_tools_agent
from langchain_core.prompts import ChatPromptTemplate
from langchain_openai import ChatOpenAI
from langchain.tools import tool
from langchain.memory import ConversationBufferMemory

# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI()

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

# --- Request Body ---
class AgentRequest(BaseModel):
    query: str
    session_id: str = "default"  # To maintain conversation history

# --- API Endpoint ---
@app.post("/agent_execute")
async def agent_execute(request: AgentRequest):
    try:
        # Get or create memory for this session
        if request.session_id not in conversation_memories:
            conversation_memories[request.session_id] = ConversationBufferMemory(memory_key="chat_history", return_messages=True)
        
        memory = conversation_memories[request.session_id]
        
        # Add user query to memory
        memory.chat_memory.add_user_message(request.query)
        
        # Execute agent with memory
        response = agent_executor.invoke({"input": request.query, "chat_history": memory.chat_memory.messages})
        answer = response.get("output", "No answer provided")
        
        # Add AI response to memory
        memory.chat_memory.add_ai_message(answer)
        
        logger.info(f"Agent response: {answer}")
        return {"answer": answer, "session_id": request.session_id}
    except Exception as e:
        logger.error(f"Agent execution failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/clear_memory")
async def clear_memory(session_id: str = "default"):
    """Clear conversation memory for a session"""
    if session_id in conversation_memories:
        del conversation_memories[session_id]
    return {"message": f"Memory cleared for session {session_id}"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8009)
