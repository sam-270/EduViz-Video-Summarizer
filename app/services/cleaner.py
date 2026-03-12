"""
Text cleaning service for EduSummarize.
Cleans and normalizes transcript text before summarization.
"""
import re
import logging

logger = logging.getLogger(__name__)

# Common filler words to remove
FILLERS = [
    r'\bum+\b', r'\buh+\b', r'\bah+\b', r'\beh+\b',
    r'\byou know\b', r'\blike\b(?=\s*,)', r'\bbasically\b(?=\s*,)',
    r'\bso+\b(?=\s*,)', r'\bright\?\s*',
]


def clean_transcript(text: str) -> str:
    """
    Clean raw transcript text.
    
    Removes fillers, fixes spacing, normalizes punctuation.
    
    Args:
        text: Raw transcript from Whisper
        
    Returns:
        Cleaned transcript text
    """
    original_words = len(text.split())
    
    # Remove filler words
    for pattern in FILLERS:
        text = re.sub(pattern, '', text, flags=re.IGNORECASE)
    
    # Fix multiple spaces
    text = re.sub(r'\s{2,}', ' ', text)
    
    # Fix multiple periods
    text = re.sub(r'\.{2,}', '.', text)
    
    # Fix space before punctuation
    text = re.sub(r'\s+([.,!?;:])', r'\1', text)
    
    # Fix missing space after punctuation
    text = re.sub(r'([.,!?;:])([A-Z])', r'\1 \2', text)
    
    # Remove empty parentheses/brackets
    text = re.sub(r'\(\s*\)', '', text)
    text = re.sub(r'\[\s*\]', '', text)
    
    # Clean up extra whitespace
    text = text.strip()
    
    cleaned_words = len(text.split())
    removed = original_words - cleaned_words
    
    if removed > 0:
        logger.info(f"Cleaning removed {removed} filler words ({original_words} → {cleaned_words})")
    
    return text


def remove_repetitions(text: str, threshold: float = 0.85) -> str:
    """
    Remove repeated sentences from text.
    
    Args:
        text: Input text
        threshold: Similarity threshold for considering sentences as duplicates
        
    Returns:
        Text with repeated sentences removed
    """
    sentences = re.split(r'(?<=[.!?])\s+', text)
    
    if len(sentences) <= 1:
        return text
    
    unique = [sentences[0]]
    
    for sentence in sentences[1:]:
        # Simple check: skip if sentence is very similar to any previous one
        is_duplicate = False
        sentence_words = set(sentence.lower().split())
        
        for prev in unique:
            prev_words = set(prev.lower().split())
            if not sentence_words or not prev_words:
                continue
            
            # Jaccard similarity
            intersection = len(sentence_words & prev_words)
            union = len(sentence_words | prev_words)
            similarity = intersection / union if union > 0 else 0
            
            if similarity >= threshold:
                is_duplicate = True
                break
        
        if not is_duplicate:
            unique.append(sentence)
    
    removed = len(sentences) - len(unique)
    if removed > 0:
        logger.info(f"Removed {removed} duplicate sentences")
    
    return ' '.join(unique)
