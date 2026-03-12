"""
Formula & Key Definition Extractor for EduSummarize.
Uses Groq API to extract formulas, equations, and key definitions from lectures.
"""
import json
import time
import logging
from groq import Groq

logger = logging.getLogger(__name__)

_client = None
_model = None


def initialize(api_key: str, model_name: str = "llama-3.3-70b-versatile"):
    """Initialize Groq API for formula extraction."""
    global _client, _model
    _client = Groq(api_key=api_key)
    _model = model_name


def extract_formulas(
    transcript: str,
    max_retries: int = 3,
    retry_wait: int = 10
) -> list:
    """
    Extract key formulas, equations, definitions, and rules from a lecture.
    
    Args:
        transcript: Cleaned transcript text
        max_retries: Max retry attempts
        retry_wait: Base wait time between retries
        
    Returns:
        List of dicts: [{type, name, content, explanation}]
        type can be: "formula", "definition", "rule", "theorem", "property"
    """
    if _client is None:
        raise ValueError("Call formula_extractor.initialize() first")
    
    prompt = f"""You are an expert educator. Extract ALL key formulas, equations, definitions, rules, theorems, and important properties from this lecture transcript.

REQUIREMENTS:
- Extract EVERY formula, equation, or mathematical expression mentioned
- Extract key definitions of important terms
- Extract rules, theorems, and properties
- Use proper notation (e.g., symbols, operators)
- If no formulas exist, extract key definitions and rules instead
- Each item needs: type, name, content (the formula/definition), brief explanation

TRANSCRIPT:
{transcript}

Respond with ONLY valid JSON in this exact format:
[
  {{
    "type": "formula",
    "name": "Quadratic Formula",
    "content": "x = (-b ± √(b² - 4ac)) / 2a",
    "explanation": "Solves for roots of ax² + bx + c = 0"
  }},
  {{
    "type": "definition",
    "name": "Primary Key",
    "content": "A column or set of columns that uniquely identifies each row in a table",
    "explanation": "Cannot contain NULL values and must be unique across all rows"
  }},
  {{
    "type": "rule",
    "name": "Referential Integrity",
    "content": "A foreign key must reference an existing primary key in the related table",
    "explanation": "Ensures consistency between related tables"
  }}
]

Extract as many items as possible. Return ONLY the JSON array, nothing else."""

    logger.info("Extracting formulas & definitions with Groq...")
    
    for attempt in range(max_retries):
        try:
            response = _client.chat.completions.create(
                model=_model,
                messages=[
                    {
                        "role": "system",
                        "content": "You are an expert educator who extracts key formulas, definitions, and rules from lectures. Always respond with valid JSON only."
                    },
                    {
                        "role": "user",
                        "content": prompt
                    }
                ],
                temperature=0.2,
                max_tokens=2048,
            )
            
            raw = response.choices[0].message.content.strip()
            
            # Clean markdown code blocks if present
            if raw.startswith("```"):
                raw = raw.split("\n", 1)[1]
                raw = raw.rsplit("```", 1)[0]
                raw = raw.strip()
            
            formulas = json.loads(raw)
            logger.info(f"Extracted {len(formulas)} formulas/definitions")
            return formulas
            
        except json.JSONDecodeError as e:
            logger.warning(f"Failed to parse JSON (attempt {attempt + 1}): {e}")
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
    
    logger.error("All retries exhausted for formula extraction")
    return []


# Type icons for formatting
TYPE_ICONS = {
    "formula": "📐",
    "definition": "📖",
    "rule": "📏",
    "theorem": "📜",
    "property": "🔑",
}


def format_formulas_text(formulas: list) -> str:
    """Format extracted formulas/definitions as readable text."""
    if not formulas:
        return ""
    
    lines = ["", "📐 KEY FORMULAS & DEFINITIONS", "=" * 40]
    
    for item in formulas:
        item_type = item.get("type", "definition")
        icon = TYPE_ICONS.get(item_type, "•")
        name = item.get("name", "Unknown")
        
        # Safely probe for hallucinated keys for the actual mathematical content/definition
        content = str(item.get("content", item.get("definition", item.get("description", item.get("formula", item.get("meaning", ""))))))
        
        # Safely probe for the explanation
        explanation = str(item.get("explanation", item.get("description", item.get("example", item.get("context", item.get("details", ""))))))
        
        lines.append(f"\n  {icon} [{item_type.upper()}] {name}")
        lines.append(f"     {content}")
        if explanation:
            lines.append(f"     → {explanation}")
    
    lines.append("\n" + "=" * 40)
    return "\n".join(lines)
