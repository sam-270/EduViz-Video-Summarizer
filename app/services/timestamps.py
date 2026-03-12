"""
Key Timestamps service for EduSummarize.
Uses Gemini API to identify the most important learning moments from a lecture.
"""
import json
import time
import logging
import google.generativeai as genai

logger = logging.getLogger(__name__)

# Reuse model from summarizer
_model = None


def initialize(api_key: str, model_name: str = "models/gemini-2.5-flash"):
    """Initialize Gemini API for timestamp extraction."""
    global _model
    genai.configure(api_key=api_key)
    _model = genai.GenerativeModel(model_name)
    logger.info(f"Timestamp extractor initialized: {model_name}")


def _format_segments_for_prompt(segments: list) -> str:
    """Format timestamped segments into a readable format for Gemini."""
    lines = []
    for seg in segments:
        start = seg["start"]
        minutes = int(start // 60)
        seconds = int(start % 60)
        time_str = f"{minutes:02d}:{seconds:02d}"
        lines.append(f"[{time_str}] {seg['text']}")
    return "\n".join(lines)


def _format_time(seconds: float) -> str:
    """Convert seconds to MM:SS or HH:MM:SS format."""
    hours = int(seconds // 3600)
    mins = int((seconds % 3600) // 60)
    secs = int(seconds % 60)
    if hours > 0:
        return f"{hours:02d}:{mins:02d}:{secs:02d}"
    return f"{mins:02d}:{secs:02d}"


def extract_key_moments(
    segments: list,
    count: int = 8,
    max_retries: int = 5,
    retry_wait: int = 60
) -> list:
    """
    Identify the most important key moments from timestamped transcript segments.
    
    Args:
        segments: List of transcript segments [{start, end, text}]
        count: Number of key moments to extract (7-8)
        max_retries: Max retry attempts for rate limits
        retry_wait: Base wait time between retries
        
    Returns:
        List of key moments:
        [{"title": str, "timestamp": float, "time": str}]
    """
    if _model is None:
        raise ValueError("Call timestamps.initialize() first")
    
    if not segments:
        logger.warning("No segments provided for timestamp extraction")
        return []
    
    # Format segments for the prompt
    formatted = _format_segments_for_prompt(segments)
    max_dur = segments[-1]["end"] if segments else 0
    
    prompt = f"""You are an expert at analyzing educational lectures. Given the following timestamped transcript, identify exactly {count} most important key learning moments.

For each moment, provide:
1. A short descriptive title (5-10 words)
2. The exact timestamp (in seconds) where this moment begins. Do NOT generate any timestamp greater than {int(max_dur)} seconds.

Focus on:
- Topic introductions and transitions
- Key concept explanations
- Important definitions or formulas
- Examples and demonstrations
- Conclusions and summaries

TIMESTAMPED TRANSCRIPT:
{formatted}

Respond with ONLY valid JSON in this exact format, nothing else:
[
  {{"title": "Introduction to the Topic", "timestamp": 0}},
  {{"title": "Key Concept Explained", "timestamp": 132}}
]

Return exactly {count} moments, ordered by timestamp (earliest first). Use the timestamp in seconds from the transcript above."""

    logger.info(f"Extracting {count} key moments with Gemini...")
    
    for attempt in range(max_retries):
        try:
            response = _model.generate_content(
                prompt,
                generation_config={
                    "temperature": 0.2,
                    "max_output_tokens": 1024,
                }
            )
            
            # Parse JSON from response
            raw = response.text.strip()
            
            # Clean up response - remove markdown code blocks if present
            if raw.startswith("```"):
                raw = raw.split("\n", 1)[1]  # Remove first line
                raw = raw.rsplit("```", 1)[0]  # Remove last ```
                raw = raw.strip()
            
            moments = json.loads(raw)
            
            # Add formatted time string
            max_dur = float(segments[-1]["end"]) if segments else 0.0
            for moment in moments:
                ts = float(moment["timestamp"])
                if max_dur > 0:
                    ts = min(ts, max_dur)
                moment["timestamp"] = ts
                moment["time"] = _format_time(ts)
            
            logger.info(f"Extracted {len(moments)} key moments")
            return moments
            
        except json.JSONDecodeError as e:
            logger.warning(f"Failed to parse JSON from Gemini: {e}")
            logger.debug(f"Raw response: {raw}")
            # Retry with a fresh request
            continue
            
        except Exception as e:
            error_str = str(e).lower()
            if "429" in str(e) or "quota" in error_str or "rate" in error_str:
                wait = retry_wait * (attempt + 1)
                logger.warning(f"Rate limit hit. Waiting {wait}s (retry {attempt + 1}/{max_retries})...")
                time.sleep(wait)
            else:
                logger.error(f"Gemini API error: {e}")
                raise
    
    logger.error("All retries exhausted for timestamp extraction")
    return []


def format_moments_text(moments: list) -> str:
    """
    Format key moments as readable text for output file.
    
    Args:
        moments: List of key moments from extract_key_moments()
        
    Returns:
        Formatted text block
    """
    if not moments:
        return ""
    
    lines = ["", "📌 KEY MOMENTS", "=" * 40]
    
    for i, moment in enumerate(moments, 1):
        lines.append(f"  ▶ {moment['title']} ({moment['time']})")
    
    lines.append("=" * 40)
    return "\n".join(lines)
