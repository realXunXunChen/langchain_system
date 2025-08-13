import re
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
import sys
import os
from langchain_community.utilities import SQLDatabase
from langchain_core.prompts import PromptTemplate
from langchain_core.runnables import RunnablePassthrough
from langchain_core.output_parsers import StrOutputParser
from langchain_openai import ChatOpenAI

app = FastAPI()

# --- Database Connection ---
DB_PATH = "G:/Application/my_script/work/qwen_code/langchain_system/sample.db"
db = SQLDatabase.from_uri(f"sqlite:///{DB_PATH}")

# --- LLM Wrapper for LangChain ---
llm = ChatOpenAI(
    model_name="ms-qwen-coder",
    openai_api_key="sk-yA0kvtU5_bx34Eyr-B_4Xg", # Virtual key
    openai_api_base="http://localhost:4000/v1", # Points to our proxy
    temperature=0 # SQL generation should be deterministic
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

# --- Request Body ---
class QueryRequest(BaseModel):
    question: str

# --- API Endpoint ---
@app.post("/query")
async def query_database(request: QueryRequest):
    try:
        # Invoke the full chain
        result = qa_chain.invoke({"question": request.question})
        return {"answer": result["result"], "generated_sql": result["query"]}
    except Exception as e:
        return HTTPException(status_code=500, detail=str(e))

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8005)