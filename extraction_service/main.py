from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from typing import List, Optional
import sys
import os
import json

# Add the parent directory to the path to allow imports
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from llm_client import get_completion

app = FastAPI()

# --- Pydantic Schemas for Extraction ---
class Person(BaseModel):
    name: str = Field(description="The name of the person")
    age: Optional[int] = Field(description="The age of the person")

class Information(BaseModel):
    people: List[Person] = Field(description="A list of people mentioned in the text")

# --- Request Body ---
class ExtractionRequest(BaseModel):
    text: str

# --- API Endpoint ---
@app.post("/extract")
async def extract_info(request: ExtractionRequest):
    try:
        # Manually construct the prompt for extraction
        schema = Information.model_json_schema()
        prompt = f"""
        Please extract the information from the following text based on the provided JSON schema.
        Respond with ONLY the JSON object that matches the schema, without any additional text or explanations.

        TEXT:
        {request.text}

        JSON SCHEMA:
        {json.dumps(schema, indent=2)}
        """
        
        messages = [{"role": "user", "content": prompt}]
        
        # Get completion from LLM
        response = get_completion("ms-qwen-coder", messages)
        raw_response_content = response.choices[0].message.content

        # Clean and parse the JSON response
        # Models sometimes wrap the JSON in ```json ... ```, so we clean that up.
        if raw_response_content.strip().startswith("```json"):
            cleaned_json = raw_response_content.strip().replace("```json", "").replace("```", "")
        else:
            cleaned_json = raw_response_content

        extracted_data = json.loads(cleaned_json)
        
        # Validate with Pydantic
        validated_data = Information.model_validate(extracted_data)
        
        return {"extracted_data": validated_data.model_dump()}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8003)
