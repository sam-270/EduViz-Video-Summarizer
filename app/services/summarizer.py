"""
Summarization service for EduSummarize.
Uses Groq API (Llama 3.3 70B) for fast, free summarization with key timestamps.
"""
import json
import time
import logging
from groq import Groq

logger = logging.getLogger(__name__)

# Cache the client
_client = None
_model = None


def initialize(api_key: str, model_name: str = "llama-3.3-70b-versatile"):
    """
    Initialize the Groq API client.
    
    Args:
        api_key: Groq API key (free from console.groq.com)
        model_name: Model to use
    """
    global _client, _model
    
    if not api_key:
        raise ValueError(
            "Groq API key is required. "
            "Get a free key at https://console.groq.com/keys "
            "and set it in app/config.py or GROQ_API_KEY env variable."
        )
    
    _client = Groq(api_key=api_key)
    _model = model_name
    logger.info(f"Groq API initialized: {model_name}")


def _format_segments(segments: list) -> str:
    """Format timestamped segments for the prompt."""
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


def summarize_with_timestamps(
    transcript: str,
    segments: list = None,
    target_words: int = 250,
    key_moments_count: int = 8,
    max_retries: int = 3,
    retry_wait: int = 10,
    generate_timestamps: bool = True
) -> dict:
    """
    Generate structured summary AND key timestamps in a single API call.
    
    Args:
        transcript: Cleaned transcript text
        segments: Timestamped segments from transcriber
        target_words: Target word count
        key_moments_count: Number of key timestamps (7-8)
        max_retries: Max retry attempts
        retry_wait: Base wait time between retries
        generate_timestamps: Whether to include timestamps
        
    Returns:
        dict with keys:
            - summary: The generated summary text
            - moments: List of key moments [{title, timestamp, time}]
    """
    if _client is None:
        raise ValueError("Call summarizer.initialize() first")
    
    min_words = max(target_words - 50, 100)
    max_words = target_words + 50
    
    # Build the prompt
    if generate_timestamps and segments:
        formatted_segments = _format_segments(segments)
        max_dur = segments[-1]["end"] if segments else 0
        
        user_prompt = f"""Analyze this timestamped lecture transcript and produce TWO things:

PART 1 — STRUCTURED STUDY NOTES:
- Write EXACTLY between {min_words} and {max_words} words
- Use markdown headings (## for main topics, ### for subtopics)
- Include ALL key definitions, concepts, formulas, and examples
- Write in clear academic English
- NO repetition, NO filler phrases

PART 2 — KEY MOMENTS:
- Identify exactly {key_moments_count} most important learning moments
- Each moment needs a short title (5-10 words) and the exact timestamp in seconds
- Do NOT generate any timestamp greater than {int(max_dur)} seconds, which is the total length of the video.

TIMESTAMPED TRANSCRIPT:
{formatted_segments}

---

Respond in this EXACT format:

[Your study notes here, {min_words}-{max_words} words]

===KEY_MOMENTS===
[{{"title": "Introduction to Topic", "timestamp": 0}}, {{"title": "Key Concept", "timestamp": 120}}]

IMPORTANT: Notes must be at least {min_words} words. KEY_MOMENTS must have exactly {key_moments_count} items as valid JSON."""
    else:
        user_prompt = f"""Write detailed, structured study notes from this lecture transcript.

REQUIREMENTS:
- Write EXACTLY between {min_words} and {max_words} words
- Use markdown headings (## for main topics, ### for subtopics)
- Include ALL key definitions, concepts, formulas, and examples
- Write in clear academic English
- NO repetition, NO filler phrases
- Cover EVERY major topic

TRANSCRIPT:
{transcript}

Write the COMPLETE notes ({min_words}-{max_words} words). Do NOT stop early."""

    logger.info(f"Generating {'summary + timestamps' if generate_timestamps else 'summary'} with Groq ({_model})...")
    
    for attempt in range(max_retries):
        try:
            response = _client.chat.completions.create(
                model=_model,
                messages=[
                    {
                        "role": "system",
                        "content": "You are an expert academic note-taker who creates detailed, well-structured study notes from lecture transcripts."
                    },
                    {
                        "role": "user",
                        "content": user_prompt
                    }
                ],
                temperature=0.3,
                max_tokens=4096,
            )
            
            raw_text = response.choices[0].message.content.strip()
            
            # Parse the response
            if generate_timestamps and segments and "===KEY_MOMENTS===" in raw_text:
                parts = raw_text.split("===KEY_MOMENTS===", 1)
                summary = parts[0].strip()
                
                # Parse key moments JSON
                moments_raw = parts[1].strip()
                if moments_raw.startswith("```"):
                    moments_raw = moments_raw.split("\n", 1)[1]
                    moments_raw = moments_raw.rsplit("```", 1)[0]
                    moments_raw = moments_raw.strip()
                
                try:
                    max_dur = float(segments[-1]["end"]) if segments else 0.0
                    moments = json.loads(moments_raw)
                    for moment in moments:
                        ts = float(moment["timestamp"])
                        if max_dur > 0:
                            ts = min(ts, max_dur)
                        moment["timestamp"] = ts
                        moment["time"] = _format_time(ts)
                    logger.info(f"Extracted {len(moments)} key moments")
                except json.JSONDecodeError as e:
                    logger.warning(f"Failed to parse timestamps JSON: {e}")
                    moments = []
            else:
                summary = raw_text
                moments = []
            
            word_count = len(summary.split())
            logger.info(f"Summary generated: {word_count} words (attempt {attempt + 1})")
            
            return {
                "summary": summary,
                "moments": moments
            }
            
        except Exception as e:
            error_str = str(e).lower()
            if "rate" in error_str or "429" in str(e) or "limit" in error_str:
                wait = retry_wait * (attempt + 1)
                logger.warning(f"Rate limit hit. Waiting {wait}s (retry {attempt + 1}/{max_retries})...")
                time.sleep(wait)
            else:
                logger.error(f"Groq API error: {e}")
                raise
    
    raise RuntimeError(
        f"All {max_retries} retries exhausted. "
        "Check your Groq API key and quota at https://console.groq.com"
    )


def format_moments_text(moments: list) -> str:
    """Format key moments as readable text for output file."""
    if not moments:
        return ""
    
    lines = ["", "📌 KEY MOMENTS", "=" * 40]
    
    for moment in moments:
        lines.append(f"  ▶ {moment['title']} ({moment['time']})")
    
    lines.append("=" * 40)
    return "\n".join(lines)
