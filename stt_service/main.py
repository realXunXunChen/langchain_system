from fastapi import FastAPI, UploadFile, File, HTTPException, Form
import whisper
import os
import soundfile as sf
import numpy as np

app = FastAPI()

# --- Whisper Model ---
# Load a small Whisper model. This will download the model if not already present.
# In a production environment, you might want to manage model downloads more explicitly.
print("Loading Whisper model...")
model = whisper.load_model("small")
print("Whisper model loaded.")

# --- API Endpoint ---
@app.post("/transcribe")
async def transcribe_audio(
    audio_file: UploadFile = File(...),
    language: str = Form(None)
):
    try:
        # Save the uploaded audio file temporarily
        temp_audio_path = f"./temp_{audio_file.filename}"
        with open(temp_audio_path, "wb") as buffer:
            buffer.write(await audio_file.read())
        
        # Transcribe the audio with optional language specification
        if language:
            result = model.transcribe(temp_audio_path, language=language)
        else:
            result = model.transcribe(temp_audio_path)
            
        transcribed_text = result["text"]
        
        # Clean up the temporary file
        os.remove(temp_audio_path)
        
        return {"transcribed_text": transcribed_text}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8010)
