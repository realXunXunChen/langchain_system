
import logging
import os
import sys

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

# --- Configuration ---
CHATBOT_WEBSOCKET_URL = "ws://localhost:8008/chat"
TTS_SERVICE_URL = "http://localhost:8011/synthesize"
TTS_API_URL = "http://localhost:9880" # GPT-SoVITS Backend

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

# --- Streamlit UI ---

st.set_page_config(layout="wide", page_title="AI Assistant")

st.title("AI Assistant Chat Interface")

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
chat_container = st.container()

with chat_container:
    for message in st.session_state.messages:
        with st.chat_message(message["role"]):
            col1, col2 = st.columns([0.9, 0.1])
            with col1:
                st.markdown(message["content"])
            with col2:
                # Unique key for each button is crucial for Streamlit
                if st.button("▶️", key=f"play_{message['id']}", help=f"Play this message"):
                    if st.session_state.selected_character_data:
                        ref_audio_filename=os.path.basename(st.session_state.selected_character_data["ref_audio_path"]),
                        print(ref_audio_filename)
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
                                st.audio(audio_data, format="audio/wav")
                    else:
                        st.warning("Please select a character first.")


# --- User Input ---
if prompt := st.chat_input("What would you like to talk about?"):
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
                # This creates a "hidden" audio player that just plays
                st.audio(audio_data, format="audio/wav", autoplay=True)

    # Rerun to update the play button for the new AI message
    st.rerun()
