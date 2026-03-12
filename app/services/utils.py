"""
Utility functions for EduSummarize.
Handles audio extraction, file management, and formatting.
"""
import os
import logging
from moviepy.editor import VideoFileClip

logger = logging.getLogger(__name__)


import subprocess

def extract_audio(video_path: str, output_path: str = "temp_audio.wav") -> str:
    """
    Extract audio from a video file and save as WAV using ultra-fast FFMPEG.
    
    Args:
        video_path: Path to the input video file
        output_path: Path for the output audio file
        
    Returns:
        Path to the extracted audio file
    """
    if not os.path.exists(video_path):
        raise FileNotFoundError(f"Video not found: {video_path}")
    
    logger.info(f"Extracting audio from: {video_path} using FFMPEG")
    
    # Run ffmpeg to extract audio. Usage: ffmpeg -y -i input.mp4 -vn -acodec pcm_s16le -ar 44100 -ac 2 output.wav
    cmd = [
        "ffmpeg",
        "-y",               # Overwrite output
        "-i", video_path,   # Input file
        "-vn",              # No video
        "-acodec", "pcm_s16le", # PCM 16-bit
        "-ar", "16000",     # 16kHz for Whisper
        "-ac", "1",         # Mono channel for Whisper
        output_path
    ]
    
    try:
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        logger.info(f"Audio saved to: {output_path}")
        return output_path
    except subprocess.CalledProcessError as e:
        logger.error(f"FFMPEG extraction failed: {e}")
        raise RuntimeError("Failed to extract audio using FFMPEG. Ensure ffmpeg is installed.")


def ensure_dir(path: str) -> str:
    """Create directory if it doesn't exist."""
    os.makedirs(path, exist_ok=True)
    return path


def format_timestamp(seconds: float) -> str:
    """Convert seconds to HH:MM:SS format."""
    hours = int(seconds // 3600)
    minutes = int((seconds % 3600) // 60)
    secs = int(seconds % 60)
    
    if hours > 0:
        return f"{hours:02d}:{minutes:02d}:{secs:02d}"
    return f"{minutes:02d}:{secs:02d}"


def cleanup_temp_files(*paths: str):
    """Remove temporary files, ignoring errors."""
    for path in paths:
        try:
            if os.path.exists(path):
                os.remove(path)
                logger.info(f"Cleaned up: {path}")
        except OSError:
            pass


def get_output_path(video_path: str, output_dir: str) -> str:
    """Generate output filename from video name."""
    import re
    base_name = os.path.splitext(os.path.basename(video_path))[0]
    # Clean up the name for Windows compatibility
    safe_name = re.sub(r'[<>:"/\\|?*&=$]', '_', base_name)
    safe_name = safe_name.replace(" ", "_")
    return os.path.join(output_dir, f"{safe_name}_summary.txt")


def cleanup_old_media(current_video_path: str = None):
    """
    Deletes all old video, audio, and report files from the app's working directories,
    except for the video currently being processed.
    """
    import glob
    import shutil

    directories_to_clean = [
        "summaries",
        "downloads",
        "temp_yt_video",
        "temp_yt_audio",
        os.path.join("app", "services", "input_videos")
    ]
    
    current_abs = os.path.abspath(current_video_path) if current_video_path and os.path.exists(current_video_path) else ""

    # Clear old keyframes too
    for directory in directories_to_clean:
        keyframes_dir = os.path.join(directory, "keyframes")
        if os.path.exists(keyframes_dir):
            try:
                shutil.rmtree(keyframes_dir)
                logger.info(f"Cleaned up old keyframes: {keyframes_dir}")
            except Exception:
                pass

    for directory in directories_to_clean:
        if not os.path.exists(directory):
            continue
            
        for filepath in glob.glob(os.path.join(directory, "*.*")):
            if os.path.isdir(filepath):
                continue
            if current_abs and os.path.abspath(filepath) == current_abs:
                continue
                
            ext = os.path.splitext(filepath)[1].lower()
            if ext in [".mp4", ".mov", ".avi", ".mkv", ".webm", ".m4a", ".wav", ".mp3", ".txt", ".pdf", ".docx"]:
                try:
                    os.remove(filepath)
                    logger.info(f"Cleaned up old data: {filepath}")
                except Exception:
                    pass
