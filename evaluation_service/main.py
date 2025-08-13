from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
import sys
import os

# Add the parent directory to the path to allow imports
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from llm_client import get_completion
from langchain.evaluation import load_evaluator
from langchain_openai import ChatOpenAI

app = FastAPI()

# --- Request Body ---
class EvaluationRequest(BaseModel):
    context: str = Field(description="The source text or context.")
    prediction: str = Field(description="The AI-generated answer to be evaluated.")
    question: str = Field(description="The original question that was asked.")

# --- LLM Wrapper for LangChain ---
llm = ChatOpenAI(
    model_name="ms-qwen-coder",
    openai_api_key="sk-yA0kvtU5_bx34Eyr-B_4Xg", # Virtual key
    openai_api_base="http://localhost:4000/v1" # Points to our proxy
)

# --- API Endpoint ---
@app.post("/evaluate/faithfulness")
async def evaluate_faithfulness(request: EvaluationRequest):
    """
    Evaluates whether the prediction is faithful to the provided context.
    It checks if all claims made in the prediction are supported by the context.
    """
    try:
        # Define the custom criterion for faithfulness
        custom_criteria = {"faithfulness": "Is the prediction grounded in the context? Does it contain any information not present in the context?"}

        # Load the criteria evaluator with the custom criteria
        evaluator = load_evaluator("criteria", llm=llm, criteria=custom_criteria)
        
        # Run the evaluation
        result = evaluator.evaluate_strings(
            prediction=request.prediction,
            input=request.question,
            reference=request.context
        )
        
        # The result dictionary contains a 'reasoning' and a 'value' (or 'score')
        return {"evaluation_result": result}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8004)
