"""
Configuration settings for EduSummarize.
All settings in one place — easy to modify.
"""
import os
from dotenv import load_dotenv

# Load environment variables from .env file (if running locally)
load_dotenv()


def _get_secret(key: str) -> str | None:
    """Read secret from environment variable first, falling back to Streamlit secrets."""
    val = os.getenv(key)
    if val:
        return val
    try:
        import streamlit as st
        return st.secrets.get(key)
    except Exception:
        return None


# ==================== LLM API ====================

# Groq API (FREE — 30 requests/min, 14,400/day)
# Get your key at: https://console.groq.com/keys
GROQ_API_KEY = _get_secret("GROQ_API_KEY")

# Model to use on Groq
# Options: "llama-3.3-70b-versatile", "llama-3.1-8b-instant", "mixtral-8x7b-32768"
# llama-3.3-70b-versatile: Best quality (used for summary)
# llama-3.1-8b-instant: Fastest, highest rate limits (used for MCQs, formulas, concept map)
GROQ_MODEL = "llama-3.3-70b-versatile"

# Fast model for secondary tasks (MCQs, formulas, concept map)
# Uses separate rate limit pool, so no conflicts with summary
GROQ_FAST_MODEL = "llama-3.1-8b-instant"

# ==================== CHAT API ===================

# Secondary Groq API Key specifically dedicated to the Chat Interface
# Prevents rate limit collisions with the main pipeline
GROQ_CHAT_API_KEY = _get_secret("GROQ_CHAT_API_KEY") or GROQ_API_KEY

# Chat model to use
GROQ_CHAT_MODEL = "llama-3.1-8b-instant"

# ==================== WHISPER ====================

# Whisper model size: "tiny", "base", "small", "medium", "large"
# "small" is the best balance for GTX 1650 (4GB VRAM)
WHISPER_MODEL = "small"

# ==================== SUMMARY ====================

# Target summary length in words
TARGET_SUMMARY_WORDS = 250

# Min and max bounds
MIN_SUMMARY_WORDS = 200
MAX_SUMMARY_WORDS = 300

# ==================== PATHS ====================

# Default output directory
OUTPUT_DIR = "summaries"

# Temp audio file name
TEMP_AUDIO = "temp_audio.wav"

# ==================== RETRY ====================

# Max retries for API rate limits (keep low to avoid burning quota)
MAX_RETRIES = 2

# Base wait time in seconds (multiplied by attempt number)
RETRY_WAIT_BASE = 5

# ==================== TIMESTAMPS ====================

# Number of key moments to extract per lecture
KEY_MOMENTS_COUNT = 8
