"""
YouTube downloader service for EduSummarize.
Uses yt-dlp to download videos from YouTube URLs.
"""
import os
import re
import logging
import subprocess

logger = logging.getLogger(__name__)


def is_youtube_url(path: str) -> bool:
    """Check if the given path is a YouTube URL."""
    youtube_patterns = [
        r'(https?://)?(www\.)?youtube\.com/watch\?v=',
        r'(https?://)?(www\.)?youtu\.be/',
        r'(https?://)?(www\.)?youtube\.com/shorts/',
    ]
    return any(re.match(pattern, path) for pattern in youtube_patterns)


def download_video(url: str, output_dir: str = "downloads") -> dict:
    """
    Download a YouTube video using yt-dlp.
    
    Args:
        url: YouTube video URL
        output_dir: Directory to save the downloaded video
        
    Returns:
        dict with: path (file path), title (video title)
    """
    os.makedirs(output_dir, exist_ok=True)
    
    output_template = os.path.join(output_dir, "%(title)s.%(ext)s")
    
    logger.info(f"Downloading video from YouTube...")
    
    try:
        # First, get video info
        info_cmd = [
            "yt-dlp",
            "--print", "title",
            "--no-download",
            url
        ]
        result = subprocess.run(info_cmd, capture_output=True, text=True, check=True)
        title = result.stdout.strip()
        logger.info(f"Video title: {title}")
        
        # Download the video (max 720p with audio, mp4 format for OpenCV compatibility)
        download_cmd = [
            "yt-dlp",
            "-f", "bestvideo[height<=720][ext=mp4]+bestaudio[ext=m4a]/best[height<=720][ext=mp4]/best",
            "--merge-output-format", "mp4",
            "-o", output_template,
            "--no-playlist",
            "--restrict-filenames",
            "--concurrent-fragments", "10",
            "--no-check-certificates",
            url
        ]
        subprocess.run(download_cmd, capture_output=True, text=True, check=True)
        
        # Find the downloaded file
        for f in os.listdir(output_dir):
            full_path = os.path.join(output_dir, f)
            if os.path.isfile(full_path):
                # Check if this is a recently created file
                logger.info(f"Downloaded: {f}")
                return {
                    "path": full_path,
                    "title": title,
                }
        
        raise FileNotFoundError("Downloaded file not found")
        
    except subprocess.CalledProcessError as e:
        logger.error(f"yt-dlp error: {e.stderr}")
        raise RuntimeError(f"Failed to download video: {e.stderr}")
    except FileNotFoundError:
        raise RuntimeError(
            "yt-dlp not found. Install with: pip install yt-dlp"
        )


def download_audio(url: str, output_path: str = "temp_audio.mp3") -> dict:
    """
    Download only the audio from a YouTube video as MP3.
    This skips the video extraction step entirely.
    
    Args:
        url: YouTube video URL
        output_path: Path for the output audio file
        
    Returns:
        dict with: path (audio file path), title (video title)
    """
    logger.info("Downloading audio from YouTube...")
    
    try:
        # Get video info
        info_cmd = [
            "yt-dlp",
            "--print", "title",
            "--print", "duration",
            "--no-download",
            url
        ]
        result = subprocess.run(info_cmd, capture_output=True, text=True, check=True)
        lines = result.stdout.strip().split("\n")
        title = lines[0] if lines else "Unknown"
        duration = lines[1] if len(lines) > 1 else "0"
        
        logger.info(f"Video: {title} ({_format_duration(duration)})")
        
        # Download audio directly as MP3
        download_cmd = [
            "yt-dlp",
            "-f", "bestaudio",
            "-x",
            "--audio-format", "mp3",
            "--audio-quality", "64K",
            "-o", output_path,
            "--no-playlist",
            "--no-check-certificates",
            url
        ]
        subprocess.run(download_cmd, capture_output=True, text=True, check=True)
        
        # yt-dlp might add extension
        actual_path = output_path
        if not os.path.exists(output_path):
            # Try with .mp3 extension added
            for ext in [".mp3", ".m4a", ".webm", ".opus"]:
                test_path = output_path + ext
                if os.path.exists(test_path):
                    actual_path = test_path
                    break
        
        if os.path.exists(actual_path):
            size_mb = os.path.getsize(actual_path) / (1024 * 1024)
            logger.info(f"Audio downloaded: {size_mb:.1f} MB")
            return {
                "path": actual_path,
                "title": title,
            }
        
        raise FileNotFoundError(f"Audio file not found at {output_path}")
        
    except subprocess.CalledProcessError as e:
        logger.error(f"yt-dlp error: {e.stderr}")
        raise RuntimeError(f"Failed to download audio: {e.stderr}")


def _format_duration(seconds_str: str) -> str:
    """Format duration in seconds to MM:SS or HH:MM:SS."""
    try:
        total = int(float(seconds_str))
        hours = total // 3600
        mins = (total % 3600) // 60
        secs = total % 60
        if hours > 0:
            return f"{hours}:{mins:02d}:{secs:02d}"
        return f"{mins}:{secs:02d}"
    except (ValueError, TypeError):
        return seconds_str
