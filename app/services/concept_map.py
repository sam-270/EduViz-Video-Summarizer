"""
Concept Map generator for EduSummarize.
Uses Groq API to identify topic relationships and generate a visual concept map.
Outputs Mermaid diagram syntax that can be rendered in markdown viewers.
"""
import json
import time
import logging
from groq import Groq

logger = logging.getLogger(__name__)

_client = None
_model = None


def initialize(api_key: str, model_name: str = "llama-3.3-70b-versatile"):
    """Initialize Groq API for concept map generation."""
    global _client, _model
    _client = Groq(api_key=api_key)
    _model = model_name


def generate_concept_map(
    transcript: str,
    max_retries: int = 3,
    retry_wait: int = 10
) -> dict:
    """
    Generate a concept map from a lecture transcript.
    
    Args:
        transcript: Cleaned transcript text
        max_retries: Max retry attempts
        retry_wait: Base wait time between retries
        
    Returns:
        dict with:
            - nodes: List of topic nodes [{id, label, type}]
            - edges: List of relationships [{from, to, label}]
            - mermaid: Mermaid diagram code
    """
    if _client is None:
        raise ValueError("Call concept_map.initialize() first")
    
    prompt = f"""Analyze this lecture transcript and create a concept map showing how topics relate to each other.

REQUIREMENTS:
- Identify 8-15 key concepts/topics from the lecture
- Map the relationships between them (e.g., "is part of", "leads to", "depends on", "is type of")
- Each concept should have a short label (2-5 words)
- Each concept should have a type: "main", "sub", or "detail"

TRANSCRIPT:
{transcript}

Respond with ONLY valid JSON in this exact format:
{{
  "title": "Lecture Topic Overview",
  "nodes": [
    {{"id": "n1", "label": "Main Concept", "type": "main"}},
    {{"id": "n2", "label": "Sub Concept", "type": "sub"}},
    {{"id": "n3", "label": "Detail", "type": "detail"}}
  ],
  "edges": [
    {{"from": "n1", "to": "n2", "label": "contains"}},
    {{"from": "n2", "to": "n3", "label": "example of"}}
  ]
}}

Return ONLY the JSON, nothing else."""

    logger.info("Generating concept map with Groq...")
    
    for attempt in range(max_retries):
        try:
            response = _client.chat.completions.create(
                model=_model,
                messages=[
                    {
                        "role": "system",
                        "content": "You are an expert educator who creates concept maps from lectures. Always respond with valid JSON only."
                    },
                    {
                        "role": "user",
                        "content": prompt
                    }
                ],
                temperature=0.3,
                max_tokens=1024,
            )
            
            raw = response.choices[0].message.content.strip()
            
            # Clean markdown code blocks
            if raw.startswith("```"):
                raw = raw.split("\n", 1)[1]
                raw = raw.rsplit("```", 1)[0]
                raw = raw.strip()
            
            data = json.loads(raw)
            
            # Generate Mermaid diagram
            mermaid = _generate_mermaid(data)
            data["mermaid"] = mermaid
            
            logger.info(f"Concept map: {len(data.get('nodes', []))} nodes, {len(data.get('edges', []))} edges")
            return data
            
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
    
    logger.error("All retries exhausted for concept map generation")
    return {"nodes": [], "edges": [], "mermaid": ""}


def _generate_mermaid(data: dict) -> str:
    """Convert concept map data to Mermaid diagram syntax."""
    lines = ["graph TD"]
    
    # All nodes use simple rectangles for maximum Mermaid version compatibility
    # (stadium shapes cause syntax errors in Mermaid 10.2.4)
    
    def _clean_label(text):
        """Sanitize label for Mermaid — remove chars that break syntax."""
        text = text.replace('"', "'").replace('(', '').replace(')', '')
        text = text.replace('[', '').replace(']', '')
        text = text.replace('{', '').replace('}', '')
        text = text.replace('|', '/').replace('>', '-').replace('<', '-')
        text = text.replace('&', 'and').replace('#', '')
        return text.strip()
    
    # Add nodes with appropriate shapes
    for node in data.get("nodes", []):
        node_id = node["id"]
        label = _clean_label(node["label"])
        lines.append(f'    {node_id}["{label}"]')
    
    # Add edges
    for edge in data.get("edges", []):
        from_id = edge["from"]
        to_id = edge["to"]
        label = edge.get("label", "")
        if label:
            label = _clean_label(label)
            lines.append(f'    {from_id} -->|{label}| {to_id}')
        else:
            lines.append(f'    {from_id} --> {to_id}')
    
    return "\n".join(lines)


def format_concept_map_text(data: dict) -> str:
    """Format concept map as readable text for output file."""
    if not data.get("nodes"):
        return ""
    
    lines = ["", "🗺️ CONCEPT MAP", "=" * 40]
    
    title = data.get("title", "Topic Relationships")
    lines.append(f"\n  📌 {title}\n")
    
    # Group nodes by type
    main_nodes = [n for n in data["nodes"] if n.get("type") == "main"]
    sub_nodes = [n for n in data["nodes"] if n.get("type") == "sub"]
    detail_nodes = [n for n in data["nodes"] if n.get("type") == "detail"]
    
    if main_nodes:
        lines.append("  🔵 Main Concepts:")
        for n in main_nodes:
            lines.append(f"     • {n['label']}")
    
    if sub_nodes:
        lines.append("  🟡 Sub Topics:")
        for n in sub_nodes:
            lines.append(f"     • {n['label']}")
    
    if detail_nodes:
        lines.append("  🟢 Details:")
        for n in detail_nodes:
            lines.append(f"     • {n['label']}")
    
    # Show relationships
    lines.append("\n  🔗 Relationships:")
    for edge in data.get("edges", []):
        from_label = next((n["label"] for n in data["nodes"] if n["id"] == edge["from"]), edge["from"])
        to_label = next((n["label"] for n in data["nodes"] if n["id"] == edge["to"]), edge["to"])
        rel = edge.get("label", "relates to")
        lines.append(f"     {from_label} ─[{rel}]→ {to_label}")
    
    # Add Mermaid code
    if data.get("mermaid"):
        lines.append(f"\n  📊 Mermaid Diagram (paste in any markdown viewer):")
        lines.append("  ```mermaid")
        for mline in data["mermaid"].split("\n"):
            lines.append(f"  {mline}")
        lines.append("  ```")
    
    lines.append("\n" + "=" * 40)
    return "\n".join(lines)
