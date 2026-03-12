"""
Chat / RAG backend for EduSummarize.
Allows the user to interactively ask questions about the processed video transcript.
Supports streaming responses using the Groq Llama 3 API.
"""
import os
import logging
from groq import Groq

logger = logging.getLogger(__name__)

def ask_question_stream(api_key: str, model: str, transcript: str, chat_history: list, user_query: str):
    """
    Takes the full video transcript, chat history, and user query,
    sending them to Groq's conversational Llama model.
    Yields chunks of text for real-time streaming in the Streamlit UI.
    """
    if not api_key:
        yield "⚠️ Error: Please provide a secondary Chat API key in the configuration."
        return

    try:
        client = Groq(api_key=api_key)
        
        # System prompt establishes the RAG constraints
        system_prompt = (
            "You are an expert, friendly AI Tutor acting entirely inside an educational video app. "
            "Your sole purpose is to help the student understand the video they just watched based on its transcript. "
            "1. ONLY answer questions using the knowledge provided in the Transcript below.\n"
            "2. If the user asks something outside the scope of the video, politely tell them that you can only answer questions related to the current lecture.\n"
            "3. Be concise, use bullet points where helpful, and write in clear, simple language.\n\n"
            f"=== VIDEO TRANSCRIPT ===\n{transcript}\n====================="
        )

        # Build message payload
        messages = [{"role": "system", "content": system_prompt}]
        
        # Append all previous interactions to maintain memory
        for msg in chat_history:
            messages.append({"role": msg["role"], "content": msg["content"]})
            
        # Add the current question
        messages.append({"role": "user", "content": user_query})

        # Request streaming completion
        stream = client.chat.completions.create(
            model=model,
            messages=messages,
            stream=True,
            temperature=0.3, # Keep answers grounded and deterministic
            max_tokens=2048
        )

        for chunk in stream:
            if chunk.choices[0].delta.content is not None:
                yield chunk.choices[0].delta.content
                
    except Exception as e:
        logger.error(f"Chat API Error: {e}")
        yield f"⚠️ API Error: {str(e)}"
