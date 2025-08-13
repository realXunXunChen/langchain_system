import streamlit as st
from audiorecorder import audiorecorder

def voice_recorder():
    """A voice recorder component using audiorecorder"""
    st.markdown("##### 🎤 Voice Message")
    audio = audiorecorder("Click to record", "Click to stop recording", key="voice_recorder")
    return audio