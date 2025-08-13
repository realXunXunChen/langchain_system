import logging
import traceback
import uuid
import shutil
import os
import json
import requests
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from typing import Optional

# --- Logging Setup ---
LOG_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'logs')
os.makedirs(LOG_DIR, exist_ok=True)
log_file_path = os.path.join(LOG_DIR, 'tts_service.log')

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(log_file_path),
        logging.StreamHandler() # Also print to console
    ]
)

app = FastAPI()

# --- Configuration ---
GPT_SOVITS_SERVER_URL = "http://localhost:9880"
# # AUDIO_DIR = "G:\\Application\\my_script\\work\\qwen_code\\langchain_system\\tts_service\\temp_audio"
# os.makedirs(AUDIO_DIR, exist_ok=True)

AUDIO_DIR = r"G:\Application\my_script\work\qwen_code\GPT-SoVITS-v4-20250422fix\output\reference_audio"

# --- API Endpoint ---
@app.post("/synthesize")
async def synthesize_speech(
    text: str = Form(...),
    text_lang: str = Form(...),
    prompt_text: str = Form(""),
    prompt_lang: str = Form(...),
    top_k: int = Form(5),
    top_p: float = Form(1.0),
    temperature: float = Form(1.0),
    speed_factor: float = Form(1.0),
    ref_audio_file: UploadFile = File(...)
):
    temp_ref_audio_path = None
    request_id = str(uuid.uuid4())
    logging.info(f"[Request ID: {request_id}] Received synthesis request.")
    
    try:
        # Save the uploaded reference audio file temporarily
        temp_filename = ref_audio_file.filename
        print(temp_filename)
        temp_ref_audio_path = os.path.join(AUDIO_DIR, temp_filename)
        
        # logging.info(f"[Request ID: {request_id}] Saving reference audio to {temp_ref_audio_path}")
        # with open(temp_ref_audio_path, "wb") as buffer:
        #     shutil.copyfileobj(ref_audio_file.file, buffer)

        payload = {
            "text": text,
            "text_lang": text_lang,
            "ref_audio_path": os.path.abspath(temp_ref_audio_path),
            "prompt_text": prompt_text,
            "prompt_lang": prompt_lang,
            "top_k": top_k,
            "top_p": top_p,
            "temperature": temperature,
            "speed_factor": speed_factor,
            "streaming_mode": True, # Always stream from backend
            "media_type": "wav"
        }
        logging.info(f"[Request ID: {request_id}] Sending payload to GPT-SoVITS backend: {json.dumps(payload, indent=2)}")
        
        response = requests.post(f"{GPT_SOVITS_SERVER_URL}/tts", json=payload, stream=True)
        response.raise_for_status()

        content_type = response.headers.get('Content-Type', 'audio/wav')
        if not content_type.startswith('audio/'):
            error_content = response.text
            logging.error(f"[Request ID: {request_id}] GPT-SoVITS backend returned non-audio content. Status: {response.status_code}, Body: {error_content}")
            try:
                error_detail = response.json()
                raise HTTPException(status_code=response.status_code, detail=f"GPT-SoVITS server error: {error_detail.get('message', str(error_detail))}")
            except json.JSONDecodeError:
                raise HTTPException(status_code=response.status_code, detail=f"GPT-SoVITS server returned non-audio content: {error_content}")

        logging.info(f"[Request ID: {request_id}] Streaming audio response to client.")
        return StreamingResponse(response.iter_content(chunk_size=8192), media_type=content_type)

    except requests.exceptions.RequestException as e:
        logging.error(f"[Request ID: {request_id}] Error connecting to GPT-SoVITS server: {e}")
        raise HTTPException(status_code=503, detail=f"Error connecting to GPT-SoVITS server: {e}")
    except Exception as e:
        logging.exception(f"[Request ID: {request_id}] An uncaught exception occurred in /synthesize")
        raise HTTPException(status_code=500, detail=f"An internal error occurred. Check logs for details. Error ID: {request_id}")
    # finally:
    #     # Clean up the temporary file
    #     if temp_ref_audio_path and os.path.exists(temp_ref_audio_path):
    #         logging.info(f"[Request ID: {request_id}] Cleaning up temporary file: {temp_ref_audio_path}")
    #         os.remove(temp_ref_audio_path)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8011)
