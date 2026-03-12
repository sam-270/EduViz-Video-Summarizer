"""
MCQ Generator service for EduSummarize.
Uses Groq API to generate multiple-choice questions from lecture transcripts.
"""
import json
import time
import logging
from groq import Groq

logger = logging.getLogger(__name__)

_client = None
_model = None


def initialize(api_key: str, model_name: str = "llama-3.3-70b-versatile"):
    """Initialize Groq API for MCQ generation."""
    global _client, _model
    _client = Groq(api_key=api_key)
    _model = model_name
    logger.info(f"MCQ Generator initialized: {model_name}")


def generate_mcqs(
    transcript: str,
    count: int = 10,
    max_retries: int = 3,
    retry_wait: int = 10
) -> list:
    """
    Generate multiple-choice questions from a lecture transcript.
    
    Args:
        transcript: Cleaned transcript text
        count: Number of MCQs to generate
        max_retries: Max retry attempts
        retry_wait: Base wait time between retries
        
    Returns:
        List of MCQ dicts: [{question, options: [a,b,c,d], answer, explanation}]
    """
    if _client is None:
        raise ValueError("Call mcq_generator.initialize() first")
    
    prompt = f"""You are an expert educator creating exam questions. Generate exactly {count} multiple-choice questions (MCQs) from this lecture transcript.

REQUIREMENTS:
- Each question must test understanding, not just recall
- Include a mix of easy, medium, and hard questions
- Each question has exactly 4 options (A, B, C, D)
- Only ONE correct answer per question
- Include a brief explanation for the correct answer
- Questions should cover different topics from the lecture

TRANSCRIPT:
{transcript}

Respond with ONLY valid JSON in this exact format:
[
  {{
    "question": "What is the purpose of entity integrity constraint?",
    "options": {{
      "A": "Ensures data types match",
      "B": "Prevents null primary keys",
      "C": "Links foreign keys to primary keys",
      "D": "Ensures unique column values"
    }},
    "answer": "B",
    "explanation": "Entity integrity constraint ensures that primary key values cannot be NULL."
  }}
]

Generate exactly {count} questions. Return ONLY the JSON array, nothing else."""

    logger.info(f"Generating {count} MCQs with Groq...")
    
    for attempt in range(max_retries):
        try:
            response = _client.chat.completions.create(
                model=_model,
                messages=[
                    {
                        "role": "system",
                        "content": "You are an expert educator who creates high-quality exam questions. Always respond with valid JSON only."
                    },
                    {
                        "role": "user",
                        "content": prompt
                    }
                ],
                temperature=0.4,
                max_tokens=2048,
            )
            
            raw = response.choices[0].message.content.strip()
            
            # Clean markdown code blocks if present
            if raw.startswith("```"):
                raw = raw.split("\n", 1)[1]
                raw = raw.rsplit("```", 1)[0]
                raw = raw.strip()
            
            mcqs = json.loads(raw)
            logger.info(f"Generated {len(mcqs)} MCQs")
            return mcqs
            
        except json.JSONDecodeError as e:
            logger.warning(f"Failed to parse MCQ JSON (attempt {attempt + 1}): {e}")
            continue
            
        except Exception as e:
            error_str = str(e).lower()
            if "rate" in error_str or "429" in str(e):
                wait = retry_wait * (attempt + 1)
                logger.warning(f"Rate limit. Waiting {wait}s...")
                time.sleep(wait)
            else:
                logger.error(f"Groq API error: {e}")
                raise
    
    logger.error("All retries exhausted for MCQ generation")
    return []


def format_mcqs_text(mcqs: list) -> str:
    """Format MCQs as readable text for output file."""
    if not mcqs:
        return ""
    
    lines = ["", "📝 MULTIPLE CHOICE QUESTIONS", "=" * 40]
    
    for i, mcq in enumerate(mcqs, 1):
        lines.append(f"\nQ{i}. {mcq['question']}")
        
        options = mcq.get("options", {})
        for key in ["A", "B", "C", "D"]:
            if key in options:
                lines.append(f"    {key}) {options[key]}")
        
        lines.append(f"    ✅ Answer: {mcq['answer']}")
        if mcq.get("explanation"):
            lines.append(f"    💡 {mcq['explanation']}")
    
    lines.append("\n" + "=" * 40)
    return "\n".join(lines)
