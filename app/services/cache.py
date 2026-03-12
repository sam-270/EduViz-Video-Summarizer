"""
Result caching service for EduSummarize.
Caches processed video results to skip re-processing on repeated submissions.

Cache key:
  - YouTube URLs → video ID (e.g., "p_di4Zn4wz4")
  - Local files   → filename + file size hash

Cache stores the full result dict as JSON + preserves the keyframes directory.
"""
import os
import re
import json
import hashlib
import shutil
import logging

logger = logging.getLogger(__name__)

CACHE_DIR = os.path.join("summaries", "cache")


def _extract_youtube_id(url: str) -> str:
    """Extract the YouTube video ID from a URL."""
    patterns = [
        r'(?:v=|youtu\.be/)([a-zA-Z0-9_-]{11})',
        r'(?:shorts/)([a-zA-Z0-9_-]{11})',
    ]
    for pattern in patterns:
        match = re.search(pattern, url)
        if match:
            return match.group(1)
    return None


def _make_local_key(file_path: str) -> str:
    """Create a cache key for a local file using name + size."""
    basename = os.path.basename(file_path)
    size = os.path.getsize(file_path) if os.path.exists(file_path) else 0
    raw = f"{basename}_{size}"
    return hashlib.md5(raw.encode()).hexdigest()[:16]


def get_cache_key(video_path: str, is_youtube: bool = False) -> str:
    """Generate a unique cache key for a video."""
    if is_youtube:
        yt_id = _extract_youtube_id(video_path)
        if yt_id:
            return f"yt_{yt_id}"
    return f"local_{_make_local_key(video_path)}"


def get_cached_result(cache_key: str) -> dict | None:
    """
    Check if a cached result exists for the given key.
    Returns the result dict if found, None otherwise.
    """
    cache_path = os.path.join(CACHE_DIR, cache_key)
    meta_path = os.path.join(cache_path, "result.json")
    
    if not os.path.exists(meta_path):
        return None
    
    try:
        with open(meta_path, "r", encoding="utf-8") as f:
            result = json.load(f)
        
        # Restore the keyframes directory path
        kf_dir = os.path.join(cache_path, "keyframes")
        if os.path.isdir(kf_dir):
            result["keyframes_dir"] = kf_dir
        
        # Restore the output text file path
        txt_path = os.path.join(cache_path, "output.txt")
        if os.path.exists(txt_path):
            result["output_path"] = txt_path
        
        logger.info(f"Cache HIT for key: {cache_key}")
        return result
        
    except (json.JSONDecodeError, KeyError) as e:
        logger.warning(f"Cache corrupted for {cache_key}: {e}")
        return None


def save_to_cache(cache_key: str, result: dict) -> None:
    """
    Save a processing result to the cache.
    Copies keyframes and the output text file into the cache directory.
    """
    cache_path = os.path.join(CACHE_DIR, cache_key)
    os.makedirs(cache_path, exist_ok=True)
    
    # Copy keyframes directory if it exists
    src_kf_dir = result.get("keyframes_dir")
    if src_kf_dir and os.path.isdir(src_kf_dir):
        dst_kf_dir = os.path.join(cache_path, "keyframes")
        if os.path.exists(dst_kf_dir):
            shutil.rmtree(dst_kf_dir)
        shutil.copytree(src_kf_dir, dst_kf_dir)
    
    # Copy the output text file
    src_txt = result.get("output_path")
    if src_txt and os.path.exists(src_txt):
        dst_txt = os.path.join(cache_path, "output.txt")
        shutil.copy2(src_txt, dst_txt)
    
    # Save the result metadata (exclude non-serializable fields)
    serializable = {}
    for k, v in result.items():
        if k in ("keyframes_dir", "output_path"):
            continue  # We store these as files, not in JSON
        try:
            json.dumps(v)  # Test if serializable
            serializable[k] = v
        except (TypeError, ValueError):
            logger.debug(f"Skipping non-serializable field: {k}")
    
    meta_path = os.path.join(cache_path, "result.json")
    with open(meta_path, "w", encoding="utf-8") as f:
        json.dump(serializable, f, indent=2, ensure_ascii=False)
    
    logger.info(f"Cached result for key: {cache_key}")


def clear_cache() -> int:
    """Clear the entire cache. Returns number of entries deleted."""
    if not os.path.isdir(CACHE_DIR):
        return 0
    entries = [d for d in os.listdir(CACHE_DIR) 
               if os.path.isdir(os.path.join(CACHE_DIR, d))]
    shutil.rmtree(CACHE_DIR, ignore_errors=True)
    return len(entries)
