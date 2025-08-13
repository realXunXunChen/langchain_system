
import logging
import os
import sys
import json

# --- Logging Setup (Must be first) ---
LOG_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'logs')
os.makedirs(LOG_DIR, exist_ok=True)
log_file_path = os.path.join(LOG_DIR, 'web_ui.log')

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(log_file_path),
        logging.StreamHandler()
    ]
)

import streamlit as st
import requests
import uuid
from websockets.sync.client import connect
import json
from audiorecorder import audiorecorder

# Import custom components
from components import voice_recorder

# --- Configuration ---
CHATBOT_WEBSOCKET_URL = "ws://localhost:8008/chat"
TTS_SERVICE_URL = "http://localhost:8011/synthesize"
TTS_API_URL = "http://localhost:9880" # GPT-SoVITS Backend
SUMMARIZATION_SERVICE_URL = "http://localhost:8001/summarize-api"
STT_SERVICE_URL = "http://localhost:8010/transcribe"
CODE_UNDERSTANDING_SERVICE_URL = "http://localhost:8006/analyze"
DATABASE_QA_SERVICE_URL = "http://localhost:8005/query"
EVALUATION_SERVICE_URL = "http://localhost:8004/evaluate/faithfulness"
EXTRACTION_SERVICE_URL = "http://localhost:8003/extract"
RAG_SERVICE_UPLOAD_URL = "http://localhost:8002/upload"
RAG_SERVICE_QUERY_URL = "http://localhost:8002/query"
AGENTS_SERVICE_URL = "http://localhost:8009/agent_execute"
API_INTERACTION_SERVICE_URL = "http://localhost:8007/interact"

# --- Helper Functions ---

def get_available_characters():
    """Fetches the list of available characters from the TTS backend."""
    try:
        gpt_response = requests.get(f"{TTS_API_URL}/get_gpt_weights")
        sovits_response = requests.get(f"{TTS_API_URL}/get_sovits_weights")
        audio_response = requests.get(f"{TTS_API_URL}/get_reference_audio")

        gpt_response.raise_for_status()
        sovits_response.raise_for_status()
        audio_response.raise_for_status()

        gpt_weights = gpt_response.json().get("gpt_weights", [])
        sovits_weights = sovits_response.json().get("sovits_weights", [])
        ref_audios = audio_response.json().get("reference_audio", [])
        # print(ref_audios)

        characters = {}
        # Assuming the lists are parallel and correspond to each other
        for i in range(min(len(gpt_weights), len(sovits_weights), len(ref_audios))):
            char_name = os.path.splitext(os.path.basename(ref_audios[i]))[0]
            characters[char_name] = {
                "name": char_name,
                "gpt_path": gpt_weights[i],
                "sovits_path": sovits_weights[i],
                "ref_audio_path": ref_audios[i]
            }
        return characters
    except requests.RequestException as e:
        st.error(f"Failed to connect to TTS backend to fetch characters: {e}")
        return {}
    except Exception as e:
        st.error(f"Error fetching characters: {e}")
        return {}

def set_character_models(character_data):
    """Sets the GPT and SoVITS models on the backend."""
    try:
        requests.get(f"{TTS_API_URL}/set_gpt_weights", params={"weights_path": character_data['gpt_path']}).raise_for_status()
        requests.get(f"{TTS_API_URL}/set_sovits_weights", params={"weights_path": character_data['sovits_path']}).raise_for_status()
        return True
    except requests.RequestException as e:
        st.error(f"Failed to set models for character {character_data['name']}: {e}")
        return False

def synthesize_audio(text, ref_audio_bytes, ref_audio_filename, prompt_text, prompt_lang, text_lang, top_k, top_p, temperature, speed_factor):
    """Calls the TTS service to synthesize audio by uploading the reference audio."""
    try:
        files = {
            'ref_audio_file': (ref_audio_filename, ref_audio_bytes, 'audio/wav')
        }
        data = {
            "text": text,
            "text_lang": text_lang,
            "prompt_text": prompt_text,
            "prompt_lang": prompt_lang,
            "top_k": top_k,
            "top_p": top_p,
            "temperature": temperature,
            "speed_factor": speed_factor,
        }
        response = requests.post(TTS_SERVICE_URL, files=files, data=data)
        response.raise_for_status()
        return response.content
    except Exception as e:
        st.error(f"Audio synthesis failed: {e}")
        return None

# --- Helper Functions ---

def summarize_text(text):
    """Calls the summarization service to summarize the provided text."""
    try:
        data = {
            "text": text,
            "model_alias": "qwen-local"
        }
        response = requests.post(SUMMARIZATION_SERVICE_URL, json=data)
        response.raise_for_status()
        return response.json().get("summary", "")
    except Exception as e:
        st.error(f"Text summarization failed: {e}")
        return None

def summarize_text_websocket(text):
    """Calls the summarization service via WebSocket to get streaming results."""
    try:
        # Import websocket client
        from websockets.sync.client import connect
        import json
        
        # Connect to WebSocket endpoint
        websocket = connect("ws://localhost:8001/summarize")
        try:
            # Send text to summarize as JSON
            request_data = {
                "text": text,
                "model_alias": "qwen-local"
            }
            websocket.send(json.dumps(request_data))
            
            # Receive the result
            result = websocket.recv()
            return result
        finally:
            websocket.close()
    except Exception as e:
        st.error(f"Text summarization via WebSocket failed: {e}")
        return None

def transcribe_audio(audio_bytes, language=None):
    """Calls the STT service to transcribe audio."""
    try:
        # Save the audio bytes to a temporary file
        import tempfile
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp_file:
            tmp_file.write(audio_bytes)
            tmp_file_path = tmp_file.name
        
        # Upload the temporary file
        with open(tmp_file_path, "rb") as f:
            files = {"audio_file": ("audio.wav", f, "audio/wav")}
            data = {}
            if language:
                data["language"] = language
                
            response = requests.post(STT_SERVICE_URL, files=files, data=data)
        
        # Clean up temporary file
        import os
        os.unlink(tmp_file_path)
        
        response.raise_for_status()
        return response.json().get("transcribed_text", "")
    except Exception as e:
        st.error(f"Audio transcription failed: {e}")
        return None

def analyze_code(code, question):
    """Calls the code understanding service to analyze code and answer questions."""
    try:
        data = {
            "code": code,
            "question": question
        }
        response = requests.post(CODE_UNDERSTANDING_SERVICE_URL, json=data)
        response.raise_for_status()
        return response.json().get("answer", "")
    except Exception as e:
        st.error(f"Code analysis failed: {e}")
        return None

def query_database(question):
    """Calls the database QA service to answer questions about the database."""
    try:
        data = {
            "question": question
        }
        response = requests.post(DATABASE_QA_SERVICE_URL, json=data)
        response.raise_for_status()
        result = response.json()
        return result.get("answer", ""), result.get("generated_sql", "")
    except Exception as e:
        st.error(f"Database query failed: {e}")
        return None, None

def evaluate_faithfulness(context, prediction, question):
    """Calls the evaluation service to evaluate faithfulness of a prediction to context."""
    try:
        data = {
            "context": context,
            "prediction": prediction,
            "question": question
        }
        response = requests.post(EVALUATION_SERVICE_URL, json=data)
        response.raise_for_status()
        return response.json().get("evaluation_result", {})
    except Exception as e:
        st.error(f"Evaluation failed: {e}")
        return None

def extract_info(text):
    """Calls the extraction service to extract structured information from text."""
    try:
        data = {
            "text": text
        }
        response = requests.post(EXTRACTION_SERVICE_URL, json=data)
        response.raise_for_status()
        return response.json().get("extracted_data", {})
    except Exception as e:
        st.error(f"Information extraction failed: {e}")
        return None

def upload_document(file_bytes, filename):
    """Uploads a document to the RAG service."""
    try:
        files = {"file": (filename, file_bytes, "application/octet-stream")}
        response = requests.post(RAG_SERVICE_UPLOAD_URL, files=files)
        response.raise_for_status()
        return response.json()
    except Exception as e:
        st.error(f"Document upload failed: {e}")
        return None

def get_rag_task_status(task_id):
    """Get the status of a RAG document processing task."""
    try:
        response = requests.get(f"{RAG_SERVICE_TASK_STATUS_URL}/{task_id}")
        response.raise_for_status()
        return response.json()
    except Exception as e:
        st.error(f"Failed to get task status: {e}")
        return None

def query_rag(question):
    """Queries the RAG service with a question."""
    try:
        data = {"question": question}
        response = requests.post(RAG_SERVICE_QUERY_URL, json=data)
        response.raise_for_status()
        result = response.json()
        return result.get("answer", ""), result.get("source_documents", [])
    except Exception as e:
        st.error(f"RAG query failed: {e}")
        return None, None

def execute_agent_task(query, session_id="default"):
    """Executes a task using the agents service."""
    try:
        data = {
            "query": query,
            "session_id": session_id
        }
        response = requests.post(AGENTS_SERVICE_URL, json=data)
        response.raise_for_status()
        return response.json().get("answer", "")
    except Exception as e:
        st.error(f"Agent execution failed: {e}")
        return None

def clear_agent_memory(session_id="default"):
    """Clears the conversation memory for an agent session."""
    try:
        response = requests.post(f"{AGENTS_SERVICE_URL}/clear_memory", json={"session_id": session_id})
        response.raise_for_status()
        return True
    except Exception as e:
        st.error(f"Failed to clear agent memory: {e}")
        return False

def interact_with_api(query):
    """Interacts with external APIs using the API interaction service."""
    try:
        data = {"query": query}
        response = requests.post(API_INTERACTION_SERVICE_URL, json=data)
        response.raise_for_status()
        return response.json().get("answer", "")
    except Exception as e:
        st.error(f"API interaction failed: {e}")
        return None

# --- Streamlit UI ---

st.set_page_config(layout="wide", page_title="AI Assistant")

# Create tabs
tab1, tab2, tab3, tab4, tab5, tab6, tab7, tab8, tab9 = st.tabs(["Chat", "Summarization", "Code Understanding", "Database QA", "Evaluation", "Information Extraction", "Document QA (RAG)", "Agents", "API Interaction"])

with tab1:
    # --- Session State Initialization ---
    if "characters" not in st.session_state:
        st.session_state.characters = get_available_characters()

    if "selected_character_data" not in st.session_state:
        st.session_state.selected_character_data = None

    if "messages" not in st.session_state:
        st.session_state.messages = []

    if "client_id" not in st.session_state:
        st.session_state.client_id = str(uuid.uuid4())

    # --- Sidebar for Controls ---
    with st.sidebar:
        st.header("Configuration")

        # Character Selection
        character_names = list(st.session_state.characters.keys())
        selected_character_name = st.selectbox(
            "Select Character Voice",
            options=character_names,
            index=0 if character_names else -1,
            key="character_select"
        )

        # Update character data and set models on the backend when selection changes
        if selected_character_name and (st.session_state.selected_character_data is None or st.session_state.selected_character_data["name"] != selected_character_name):
            st.session_state.selected_character_data = st.session_state.characters[selected_character_name]
            with st.spinner(f"Loading character '{selected_character_name}'..."):
                set_character_models(st.session_state.selected_character_data)
            st.success(f"Character '{selected_character_name}' loaded!")

        st.divider()

        # TTS Parameters
        st.subheader("TTS Parameters")
        
        # Using defaults from the screenshot and user request
        text_lang = st.selectbox("Output Language", options=["zh", "en", "ja"], index=0) # Default to 'ja'
        prompt_lang = st.selectbox("Reference Audio Language", options=["zh", "en", "ja"], index=2) # Default to 'zh'
        
        speed_factor = st.slider("Speech Speed", 0.6, 1.65, 1.0, 0.05)

        with st.expander("Advanced Sampling Settings"):
            top_k = st.slider("Top-K", 1, 100, 75)
            top_p = st.slider("Top-P", 0.0, 1.0, 1.0, 0.05)
            temperature = st.slider("Temperature", 0.0, 1.0, 1.0, 0.05)

    # --- Main Chat Area ---
    st.header("AI Assistant Chat")
    chat_container = st.container()

    with chat_container:
        for message in st.session_state.messages:
            with st.chat_message(message["role"]):
                # For user messages, we might want to add a play button
                # For AI messages, we just display the content and auto-play audio
                if message["role"] == "user":
                    col1, col2 = st.columns([0.9, 0.1])
                    with col1:
                        st.markdown(message["content"])
                    with col2:
                        # Play button for user messages
                        if st.button("▶️", key=f"play_{message['id']}", help=f"Play this message"):
                            if st.session_state.selected_character_data:
                                # Check if we have cached audio data
                                audio_key = f"audio_{message['id']}"
                                if audio_key in st.session_state:
                                    # Use cached audio data
                                    st.audio(st.session_state[audio_key], format="audio/wav")
                                else:
                                    # Synthesize audio if not cached
                                    with st.spinner("Synthesizing audio..."):
                                        audio_data = synthesize_audio(
                                            text=message["content"],
                                            ref_audio_bytes=open(st.session_state.selected_character_data["ref_audio_path"], 'rb').read(),
                                            ref_audio_filename=os.path.basename(st.session_state.selected_character_data["ref_audio_path"]),
                                            prompt_text="", # Assuming no prompt text for on-demand playback
                                            prompt_lang=prompt_lang,
                                            text_lang=text_lang,
                                            top_k=top_k,
                                            top_p=top_p,
                                            temperature=temperature,
                                            speed_factor=speed_factor
                                        )
                                        if audio_data:
                                            # Cache the audio data
                                            st.session_state[audio_key] = audio_data
                                            st.audio(audio_data, format="audio/wav")
                            else:
                                st.warning("Please select a character first.")
                else:
                    # AI messages
                    col1, col2 = st.columns([0.9, 0.1])
                    with col1:
                        st.markdown(message["content"])
                    with col2:
                        # Play button for AI messages
                        if st.button("▶️", key=f"play_{message['id']}", help=f"Play this message"):
                            if st.session_state.selected_character_data:
                                # Check if we have cached audio data
                                audio_key = f"audio_{message['id']}"
                                if audio_key in st.session_state:
                                    # Use cached audio data
                                    st.audio(st.session_state[audio_key], format="audio/wav")
                                else:
                                    # Synthesize audio if not cached
                                    with st.spinner("Synthesizing audio..."):
                                        audio_data = synthesize_audio(
                                            text=message["content"],
                                            ref_audio_bytes=open(st.session_state.selected_character_data["ref_audio_path"], 'rb').read(),
                                            ref_audio_filename=os.path.basename(st.session_state.selected_character_data["ref_audio_path"]),
                                            prompt_text="", # Assuming no prompt text for on-demand playback
                                            prompt_lang=prompt_lang,
                                            text_lang=text_lang,
                                            top_k=top_k,
                                            top_p=top_p,
                                            temperature=temperature,
                                            speed_factor=speed_factor
                                        )
                                        if audio_data:
                                            # Cache the audio data
                                            st.session_state[audio_key] = audio_data
                                            st.audio(audio_data, format="audio/wav")
                            else:
                                st.warning("Please select a character first.")

    # --- User Input Area ---
    # Use columns to place voice recorder next to the chat input
    col1, col2 = st.columns([0.1, 0.9])
    
    with col1:
        audio = voice_recorder()
        
    with col2:
        # Text input with a unique key to avoid duplication error
        prompt = st.chat_input("What would you like to talk about?", key="chat_input")
        
    # Handle voice input from recorder
    if audio is not None and len(audio) > 0:
        # Check if this is a new recording (not already processed)
        audio_bytes_data = audio.raw_data if hasattr(audio, 'raw_data') else audio.export().read()
        audio_hash = hash(audio_bytes_data)
        if ('last_processed_audio' not in st.session_state or 
            st.session_state.last_processed_audio != audio_hash):
            
            with st.spinner("Transcribing audio..."):
                # Export audio to bytes
                audio_bytes = audio.export().read()
                transcribed_text = transcribe_audio(audio_bytes)
                if transcribed_text:
                    prompt = transcribed_text
                    st.success("Audio transcribed successfully!")
                    # Mark this audio as processed
                    st.session_state.last_processed_audio = audio_hash
                else:
                    st.error("Failed to transcribe audio. Please try again.")
    
    # No sidebar voice input - all voice functionality is in the chat input area
    pass
    
    # Process user input (either text or voice)
    if prompt:
        # Add user message to chat history
        user_message_id = str(uuid.uuid4())
        st.session_state.messages.append({"role": "user", "content": prompt, "id": user_message_id})
        
        # Display user message
        with st.chat_message("user"):
            col1, col2 = st.columns([0.9, 0.1])
            with col1:
                st.markdown(prompt)
            with col2:
                if st.button("▶️", key=f"play_{user_message_id}", help="Play this message"):
                    if st.session_state.selected_character_data:
                        # Check if we have cached audio data
                        audio_key = f"audio_{user_message_id}"
                        if audio_key in st.session_state:
                            # Use cached audio data
                            st.audio(st.session_state[audio_key], format="audio/wav")
                        else:
                            # Synthesize audio if not cached
                            with st.spinner("Synthesizing audio..."):
                                audio_data = synthesize_audio(
                                    text=prompt,
                                    ref_audio_bytes=open(st.session_state.selected_character_data["ref_audio_path"], 'rb').read(),
                                    ref_audio_filename=os.path.basename(st.session_state.selected_character_data["ref_audio_path"]),
                                    prompt_text="",
                                    prompt_lang=prompt_lang,
                                    text_lang=text_lang,
                                    top_k=top_k,
                                    top_p=top_p,
                                    temperature=temperature,
                                    speed_factor=speed_factor
                                )
                                if audio_data:
                                    # Cache the audio data
                                    st.session_state[audio_key] = audio_data
                                    st.audio(audio_data, format="audio/wav")
                    else:
                        st.warning("Please select a character first.")

        # Get AI response
        with st.chat_message("assistant"):
            message_placeholder = st.empty()
            full_response = ""
            
            try:
                with connect(f"{CHATBOT_WEBSOCKET_URL}?client_id={st.session_state.client_id}") as websocket:
                    websocket.send(prompt)
                    full_response = websocket.recv()
                    message_placeholder.markdown(full_response)

            except Exception as e:
                full_response = f"Error connecting to chatbot: {e}"
                message_placeholder.error(full_response)

        # Add AI response to chat history
        ai_message_id = str(uuid.uuid4())
        st.session_state.messages.append({"role": "assistant", "content": full_response, "id": ai_message_id})

        # Auto-play the new AI response
        if st.session_state.selected_character_data and full_response:
            with st.spinner("Synthesizing auto-play audio..."):
                audio_data = synthesize_audio(
                    text=full_response,
                    ref_audio_bytes=open(st.session_state.selected_character_data["ref_audio_path"], 'rb').read(),
                    ref_audio_filename=os.path.basename(st.session_state.selected_character_data["ref_audio_path"]),
                    prompt_text="",
                    prompt_lang=prompt_lang,
                    text_lang=text_lang,
                    top_k=top_k,
                    top_p=top_p,
                    temperature=temperature,
                    speed_factor=speed_factor
                )
                if audio_data:
                    # Store the audio data in session state so it persists
                    st.session_state[f"audio_{ai_message_id}"] = audio_data
                    # Display the audio player with a unique key
                    st.audio(audio_data, format="audio/wav", autoplay=True)

        # Rerun to update the play button for the new AI message
        st.rerun()

with tab2:
    st.header("Text Summarization")
    st.markdown("Enter text below to get a summary using the AI summarization service.")
    
    # Initialize session state for summarization
    if "summary_text" not in st.session_state:
        st.session_state.summary_text = ""
    if "summary_result" not in st.session_state:
        st.session_state.summary_result = ""
    if "transcribed_text" not in st.session_state:
        st.session_state.transcribed_text = ""
        
    # Voice input for summarization
    st.subheader("Voice Input for Summarization")
    col1, col2 = st.columns([0.1, 0.9])
    
    with col1:
        st.markdown("##### 🎤 Record")
        audio = audiorecorder("Record", "Stop", key="summarization_recorder")
        
    with col2:
        st.markdown("##### 📝 Text Input")
        # Text input for summarization
        input_text = st.text_area("Input Text", value=st.session_state.transcribed_text, height=200, key="summary_input")
        
    # Handle voice input for summarization
    if audio is not None and len(audio) > 0:
        # Check if this is a new recording (not already processed)
        audio_bytes_data = audio.raw_data if hasattr(audio, 'raw_data') else audio.export().read()
        audio_hash = hash(audio_bytes_data)
        if ('last_processed_audio_summarization' not in st.session_state or 
            st.session_state.last_processed_audio_summarization != audio_hash):
            
            with st.spinner("Transcribing audio for summarization..."):
                # Export audio to bytes
                audio_bytes = audio.export().read()
                transcribed_text = transcribe_audio(audio_bytes)
                if transcribed_text:
                    # Update the transcribed text in session state
                    st.session_state.transcribed_text = transcribed_text
                    st.success("Audio transcribed successfully!")
                    # Mark this audio as processed
                    st.session_state.last_processed_audio_summarization = audio_hash
                    # Rerun to update the text area
                    st.rerun()
                else:
                    st.error("Failed to transcribe audio. Please try again.")
    
    # Use either the transcribed text or manually entered text
    text_to_summarize = st.session_state.transcribed_text if st.session_state.transcribed_text else input_text
    
    # Summarize button
    if st.button("Summarize"):
        if text_to_summarize.strip():
            with st.spinner("Generating summary..."):
                # Use the unified REST API for summarization
                summary = summarize_text_websocket(text_to_summarize)
                    
                if summary:
                    st.session_state.summary_result = summary
        else:
            st.warning("Please enter some text to summarize or record a voice message.")
    
    # Display summary result
    if st.session_state.summary_result:
        st.subheader("Summary")
        st.write(st.session_state.summary_result)
        
        # Option to play summary as audio
        st.subheader("Listen to Summary")
        if st.session_state.selected_character_data:
            if st.button("▶️ Play Summary"):
                with st.spinner("Synthesizing audio for summary..."):
                    audio_data = synthesize_audio(
                        text=st.session_state.summary_result,
                        ref_audio_bytes=open(st.session_state.selected_character_data["ref_audio_path"], 'rb').read(),
                        ref_audio_filename=os.path.basename(st.session_state.selected_character_data["ref_audio_path"]),
                        prompt_text="",
                        prompt_lang=prompt_lang,
                        text_lang=text_lang,
                        top_k=top_k,
                        top_p=top_p,
                        temperature=temperature,
                        speed_factor=speed_factor
                    )
                    if audio_data:
                        st.audio(audio_data, format="audio/wav")
        else:
            st.warning("Please select a character in the Chat tab to enable audio playback.")
        
        # Option to copy to clipboard
        st.subheader("Copy Summary")
        st.code(st.session_state.summary_result, language="text")

with tab3:
    st.header("Code Understanding")
    st.markdown("Paste your code snippet and ask questions about it.")
    
    # Initialize session state for code understanding
    if "code_snippet" not in st.session_state:
        st.session_state.code_snippet = ""
    if "code_question" not in st.session_state:
        st.session_state.code_question = ""
    if "code_analysis_result" not in st.session_state:
        st.session_state.code_analysis_result = ""
    
    # Code input
    st.subheader("Code Snippet")
    code_snippet = st.text_area(
        "Paste your code here:",
        height=300,
        key="code_input",
        value=st.session_state.code_snippet,
        placeholder="# Enter your Python code here\n\ndef example_function():\n    pass"
    )
    
    # Question input
    st.subheader("Question")
    question = st.text_input(
        "What would you like to know about this code?",
        key="question_input",
        value=st.session_state.code_question,
        placeholder="e.g., What does this function do?"
    )
    
    # Analyze button
    if st.button("Analyze Code"):
        if code_snippet.strip() and question.strip():
            with st.spinner("Analyzing code..."):
                analysis = analyze_code(code_snippet, question)
                if analysis:
                    st.session_state.code_analysis_result = analysis
                    st.session_state.code_snippet = code_snippet
                    st.session_state.code_question = question
        else:
            st.warning("Please provide both code and a question.")
    
    # Display analysis result
    if st.session_state.code_analysis_result:
        st.subheader("Analysis")
        st.markdown(st.session_state.code_analysis_result)
        
        # Option to copy to clipboard
        st.subheader("Copy Analysis")
        st.code(st.session_state.code_analysis_result, language="text")

with tab4:
    st.header("Database QA")
    st.markdown("Ask questions about the database in natural language.")
    
    # Information about the database schema
    st.info("Database Schema: employees table with columns (id, name, salary)")
    
    # Initialize session state for database QA
    if "db_question" not in st.session_state:
        st.session_state.db_question = ""
    if "db_answer" not in st.session_state:
        st.session_state.db_answer = ""
    if "generated_sql" not in st.session_state:
        st.session_state.generated_sql = ""
    
    # Question input
    st.subheader("Question")
    db_question = st.text_input(
        "Ask a question about the database:",
        key="db_question_input",
        value=st.session_state.db_question,
        placeholder="e.g., Who has the highest salary?"
    )
    
    # Query button
    if st.button("Query Database"):
        if db_question.strip():
            with st.spinner("Querying database..."):
                answer, sql_query = query_database(db_question)
                if answer is not None and sql_query is not None:
                    st.session_state.db_answer = answer
                    st.session_state.generated_sql = sql_query
                    st.session_state.db_question = db_question
                else:
                    st.error("Failed to query the database. Please try again.")
        else:
            st.warning("Please enter a question.")
    
    # Display results
    if st.session_state.db_answer:
        st.subheader("Answer")
        st.write(st.session_state.db_answer)
        
        st.subheader("Generated SQL")
        st.code(st.session_state.generated_sql, language="sql")
        
        # Option to copy to clipboard
        st.subheader("Copy Answer")
        st.code(st.session_state.db_answer, language="text")

with tab5:
    st.header("Evaluation")
    st.markdown("Evaluate the faithfulness of AI-generated answers to provided context.")
    
    # Initialize session state for evaluation
    if "eval_context" not in st.session_state:
        st.session_state.eval_context = ""
    if "eval_question" not in st.session_state:
        st.session_state.eval_question = ""
    if "eval_prediction" not in st.session_state:
        st.session_state.eval_prediction = ""
    if "eval_result" not in st.session_state:
        st.session_state.eval_result = {}
    
    # Context input
    st.subheader("Context")
    context = st.text_area(
        "Provide the context/source information:",
        height=150,
        key="eval_context_input",
        value=st.session_state.eval_context,
        placeholder="Enter the context that the prediction should be based on..."
    )
    
    # Question input
    st.subheader("Question")
    question = st.text_input(
        "Enter the original question:",
        key="eval_question_input",
        value=st.session_state.eval_question,
        placeholder="Enter the question that was asked..."
    )
    
    # Prediction input
    st.subheader("Prediction")
    prediction = st.text_area(
        "Enter the AI-generated answer to evaluate:",
        height=150,
        key="eval_prediction_input",
        value=st.session_state.eval_prediction,
        placeholder="Enter the answer generated by the AI model..."
    )
    
    # Evaluate button
    if st.button("Evaluate Faithfulness"):
        if context.strip() and question.strip() and prediction.strip():
            with st.spinner("Evaluating faithfulness..."):
                result = evaluate_faithfulness(context, prediction, question)
                if result is not None:
                    st.session_state.eval_result = result
                    st.session_state.eval_context = context
                    st.session_state.eval_question = question
                    st.session_state.eval_prediction = prediction
                else:
                    st.error("Failed to evaluate faithfulness. Please try again.")
        else:
            st.warning("Please provide context, question, and prediction.")
    
    # Display evaluation result
    if st.session_state.eval_result:
        st.subheader("Evaluation Result")
        eval_result = st.session_state.eval_result
        
        # Display score/value
        score = eval_result.get("score", eval_result.get("value", "N/A"))
        st.metric("Faithfulness Score", score)
        
        # Display reasoning
        reasoning = eval_result.get("reasoning", "No reasoning provided")
        st.subheader("Reasoning")
        st.write(reasoning)
        
        # Option to copy to clipboard
        st.subheader("Copy Evaluation")
        st.code(f"Score: {score}\nReasoning: {reasoning}", language="text")

with tab6:
    st.header("Information Extraction")
    st.markdown("Extract structured information (people and their ages) from text.")
    
    # Initialize session state for extraction
    if "extraction_text" not in st.session_state:
        st.session_state.extraction_text = ""
    if "extraction_result" not in st.session_state:
        st.session_state.extraction_result = {}
    
    # Text input
    st.subheader("Text to Analyze")
    extraction_text = st.text_area(
        "Enter text to extract information from:",
        height=200,
        key="extraction_input",
        value=st.session_state.extraction_text,
        placeholder="Enter text containing information about people and their ages..."
    )
    
    # Example text
    if st.button("Load Example"):
        example_text = "John is 40 years old. His friend, Jane, is 35. Their colleague, Bob, is also a friend."
        st.session_state.extraction_text = example_text
        st.rerun()
    
    # Extract button
    if st.button("Extract Information"):
        if extraction_text.strip():
            with st.spinner("Extracting information..."):
                result = extract_info(extraction_text)
                if result is not None:
                    st.session_state.extraction_result = result
                    st.session_state.extraction_text = extraction_text
                else:
                    st.error("Failed to extract information. Please try again.")
        else:
            st.warning("Please enter some text to analyze.")
    
    # Display extraction result
    if st.session_state.extraction_result:
        st.subheader("Extracted Information")
        extracted_data = st.session_state.extraction_result
        
        # Display people information in a table
        people = extracted_data.get("people", [])
        if people:
            st.table(people)
        else:
            st.info("No people information extracted.")
        
        # Show raw JSON
        st.subheader("Raw JSON")
        st.json(extracted_data)
        
        # Option to copy to clipboard
        st.subheader("Copy JSON")
        st.code(json.dumps(extracted_data, indent=2), language="json")

with tab7:
    st.header("Document QA (RAG)")
    st.markdown("Upload documents and ask questions about their content.")
    
    # Initialize session state for RAG
    if "rag_question" not in st.session_state:
        st.session_state.rag_question = ""
    if "rag_answer" not in st.session_state:
        st.session_state.rag_answer = ""
    if "rag_sources" not in st.session_state:
        st.session_state.rag_sources = []
    # Initialize session state for document upload task
    if "rag_task_id" not in st.session_state:
        st.session_state.rag_task_id = None
    if "rag_task_status" not in st.session_state:
        st.session_state.rag_task_status = None
    
    # Document upload section
    st.subheader("Upload Document")
    uploaded_file = st.file_uploader(
        "Choose a document to upload:",
        type=["txt", "pdf", "doc", "docx", "md", "epub"],
        key="rag_uploader"
    )
    
    if uploaded_file is not None:
        with st.spinner("Uploading document..."):
            file_bytes = uploaded_file.read()
            response = upload_document(file_bytes, uploaded_file.name)
            if response:
                st.success(response.get("message", "Upload started"))
                # Store task ID for status tracking
                st.session_state.rag_task_id = response.get("task_id")
                st.session_state.rag_task_status = "PENDING"
            else:
                st.error("Failed to upload document. Please try again.")
    
    # Check task status if we have a task ID
    if st.session_state.rag_task_id:
        task_status = get_rag_task_status(st.session_state.rag_task_id)
        if task_status:
            st.session_state.rag_task_status = task_status.get("state")
            status_message = task_status.get("status")
            
            # Display progress
            if st.session_state.rag_task_status == "PROGRESS":
                st.info(f"Processing: {status_message}")
            elif st.session_state.rag_task_status == "SUCCESS":
                st.success(f"Processing complete: {status_message}")
                # Clear task ID after completion
                st.session_state.rag_task_id = None
            elif st.session_state.rag_task_status == "FAILURE":
                st.error(f"Processing failed: {status_message}")
                # Clear task ID after failure
                st.session_state.rag_task_id = None
            else:
                st.info(f"Status: {st.session_state.rag_task_status} - {status_message}")
    
    # Example document
    if st.button("Load Example Document"):
        # Create a temporary example document
        example_content = "This is an example document for the RAG service. It contains information about the system architecture and components. The system uses a microservices architecture with multiple interconnected services."
        import tempfile
        with tempfile.NamedTemporaryFile(suffix=".txt", delete=False) as tmp_file:
            tmp_file.write(example_content.encode('utf-8'))
            tmp_file_path = tmp_file.name
        
        with open(tmp_file_path, "rb") as f:
            file_bytes = f.read()
            response = upload_document(file_bytes, "example_document.txt")
            if response:
                st.success(response.get("message", "Upload started"))
                # Store task ID for status tracking
                st.session_state.rag_task_id = response.get("task_id")
                st.session_state.rag_task_status = "PENDING"
            else:
                st.error("Failed to upload example document. Please try again.")
        
        # Clean up temporary file
        import os
        os.unlink(tmp_file_path)
    
    # Question section
    st.subheader("Ask a Question")
    rag_question = st.text_input(
        "Enter your question about the uploaded documents:",
        key="rag_question_input",
        value=st.session_state.rag_question,
        placeholder="e.g., What is the system architecture?"
    )
    
    if st.button("Get Answer"):
        if rag_question.strip():
            with st.spinner("Searching documents and generating answer..."):
                answer, sources = query_rag(rag_question)
                if answer is not None and sources is not None:
                    st.session_state.rag_answer = answer
                    st.session_state.rag_sources = sources
                    st.session_state.rag_question = rag_question
                else:
                    st.error("Failed to get answer. Please try again.")
        else:
            st.warning("Please enter a question.")
    
    # Display results
    if st.session_state.rag_answer:
        st.subheader("Answer")
        st.write(st.session_state.rag_answer)
        
        # Add TTS button for the answer
        if st.session_state.selected_character_data:
            if st.button("▶️ Play Answer"):
                with st.spinner("Synthesizing audio for answer..."):
                    audio_data = synthesize_audio(
                        text=st.session_state.rag_answer,
                        ref_audio_bytes=open(st.session_state.selected_character_data["ref_audio_path"], 'rb').read(),
                        ref_audio_filename=os.path.basename(st.session_state.selected_character_data["ref_audio_path"]),
                        prompt_text="",
                        prompt_lang=prompt_lang,
                        text_lang=text_lang,
                        top_k=top_k,
                        top_p=top_p,
                        temperature=temperature,
                        speed_factor=speed_factor
                    )
                    if audio_data:
                        st.audio(audio_data, format="audio/wav")
        else:
            st.warning("Please select a character in the Chat tab to enable audio playback.")
        
        st.subheader("Source Documents")
        if st.session_state.rag_sources:
            for i, source in enumerate(st.session_state.rag_sources):
                st.markdown(f"**Source {i+1}:**")
                st.json(source)
        else:
            st.info("No source documents found.")
        
        # Option to copy to clipboard
        st.subheader("Copy Answer")
        st.code(st.session_state.rag_answer, language="text")

with tab8:
    st.header("Agents")
    st.markdown("Use intelligent agents to perform complex tasks by coordinating multiple services.")
    
    # Initialize session state for agents
    if "agent_query" not in st.session_state:
        st.session_state.agent_query = ""
    if "agent_answer" not in st.session_state:
        st.session_state.agent_answer = ""
    if "agent_session_id" not in st.session_state:
        st.session_state.agent_session_id = "default_session"
    
    # Session ID input
    st.subheader("Session")
    session_id = st.text_input(
        "Enter a session ID to maintain conversation context:",
        key="agent_session_id_input",
        value=st.session_state.agent_session_id,
        placeholder="e.g., session_1"
    )
    
    # Query input
    st.subheader("Task")
    agent_query = st.text_area(
        "Describe the task you want the agent to perform:",
        height=150,
        key="agent_query_input",
        value=st.session_state.agent_query,
        placeholder="e.g., Summarize the following document and then extract key information..."
    )
    
    # Example tasks
    st.subheader("Example Tasks")
    example_tasks = {
        "Document Analysis": "Analyze this document and extract key technical terms: LangChain is a framework for developing applications powered by language models. It enables applications that are data-aware and agentic.",
        "Multi-step Task": "First, find the current weather in Beijing. Then, summarize the information in a concise way.",
        "Code Analysis": "Analyze this Python code and explain what it does: def fibonacci(n): a, b = 0, 1 for _ in range(n): yield a a, b = b, a + b",
        "Database Query": "Find out how many employees are in the company and who has the highest salary."
    }
    
    selected_example = st.selectbox(
        "Select an example task:",
        options=list(example_tasks.keys()),
        index=0
    )
    
    if st.button("Load Example Task"):
        st.session_state.agent_query = example_tasks[selected_example]
        st.rerun()
    
    # Execute button
    if st.button("Execute Task"):
        if agent_query.strip():
            with st.spinner("Executing task with agent..."):
                answer = execute_agent_task(agent_query, session_id)
                if answer is not None:
                    st.session_state.agent_answer = answer
                    st.session_state.agent_query = agent_query
                    st.session_state.agent_session_id = session_id
                else:
                    st.error("Failed to execute task. Please try again.")
        else:
            st.warning("Please enter a task for the agent to perform.")
    
    # Clear memory button
    if st.button("Clear Conversation Memory"):
        success = clear_agent_memory(session_id)
        if success:
            st.success(f"Memory cleared for session {session_id}")
        else:
            st.error("Failed to clear memory. Please try again.")
    
    # Display results
    if st.session_state.agent_answer:
        st.subheader("Result")
        st.write(st.session_state.agent_answer)
        
        # Add TTS button for the answer
        if st.session_state.selected_character_data:
            if st.button("▶️ Play Result"):
                with st.spinner("Synthesizing audio for result..."):
                    audio_data = synthesize_audio(
                        text=st.session_state.agent_answer,
                        ref_audio_bytes=open(st.session_state.selected_character_data["ref_audio_path"], 'rb').read(),
                        ref_audio_filename=os.path.basename(st.session_state.selected_character_data["ref_audio_path"]),
                        prompt_text="",
                        prompt_lang=prompt_lang,
                        text_lang=text_lang,
                        top_k=top_k,
                        top_p=top_p,
                        temperature=temperature,
                        speed_factor=speed_factor
                    )
                    if audio_data:
                        st.audio(audio_data, format="audio/wav")
        else:
            st.warning("Please select a character in the Chat tab to enable audio playback.")
        
        # Option to copy to clipboard
        st.subheader("Copy Result")
        st.code(st.session_state.agent_answer, language="text")

with tab9:
    st.header("API Interaction")
    st.markdown("Interact with external APIs using natural language queries.")
    
    # Initialize session state for API interaction
    if "api_query" not in st.session_state:
        st.session_state.api_query = ""
    if "api_answer" not in st.session_state:
        st.session_state.api_answer = ""
    
    # Query input
    st.subheader("API Query")
    api_query = st.text_area(
        "Describe what you want to do with external APIs:",
        height=150,
        key="api_query_input",
        value=st.session_state.api_query,
        placeholder="e.g., What is the current weather in London? or Find information about Germany."
    )
    
    # Example queries
    st.subheader("Example Queries")
    example_queries = {
        "Weather Information": "What is the current weather in London?",
        "Country Information": "Find information about Germany. What is its capital and population?",
        "Currency Exchange": "What is the exchange rate between USD and EUR?",
        "Stock Prices": "What is the current price of Apple stock?"
    }
    
    selected_example_query = st.selectbox(
        "Select an example query:",
        options=list(example_queries.keys()),
        index=0
    )
    
    if st.button("Load Example Query"):
        st.session_state.api_query = example_queries[selected_example_query]
        st.rerun()
    
    # Execute button
    if st.button("Interact with API"):
        if api_query.strip():
            with st.spinner("Interacting with API..."):
                answer = interact_with_api(api_query)
                if answer is not None:
                    st.session_state.api_answer = answer
                    st.session_state.api_query = api_query
                else:
                    st.error("Failed to interact with API. Please try again.")
        else:
            st.warning("Please enter a query for the API interaction service.")
    
    # Display results
    if st.session_state.api_answer:
        st.subheader("API Response")
        st.write(st.session_state.api_answer)
        
        # Add TTS button for the answer
        if st.session_state.selected_character_data:
            if st.button("▶️ Play API Response"):
                with st.spinner("Synthesizing audio for API response..."):
                    audio_data = synthesize_audio(
                        text=st.session_state.api_answer,
                        ref_audio_bytes=open(st.session_state.selected_character_data["ref_audio_path"], 'rb').read(),
                        ref_audio_filename=os.path.basename(st.session_state.selected_character_data["ref_audio_path"]),
                        prompt_text="",
                        prompt_lang=prompt_lang,
                        text_lang=text_lang,
                        top_k=top_k,
                        top_p=top_p,
                        temperature=temperature,
                        speed_factor=speed_factor
                    )
                    if audio_data:
                        st.audio(audio_data, format="audio/wav")
        else:
            st.warning("Please select a character in the Chat tab to enable audio playback.")
        
        # Option to copy to clipboard
        st.subheader("Copy API Response")
        st.code(st.session_state.api_answer, language="text")
