"""
Transcription service for EduSummarize.
Uses Groq's Whisper API for fast cloud-based transcription with timestamps.
Falls back to local faster-whisper if Groq fails.
"""
import os
import logging
import subprocess
from groq import Groq

logger = logging.getLogger(__name__)


def _compress_audio(wav_path: str) -> str:
    """
    Compress WAV to MP3 using ffmpeg for Groq upload (25MB limit).
    126MB WAV → ~10MB MP3.
    """
    mp3_path = wav_path.replace(".wav", ".mp3")
    
    try:
        logger.info("Compressing audio to MP3 for upload...")
        subprocess.run(
            [
                "ffmpeg", "-y", "-i", wav_path,
                "-vn",                  # no video
                "-acodec", "libmp3lame",
                "-ab", "64k",           # 64kbps = good enough for speech
                "-ar", "16000",         # 16kHz sample rate (Whisper standard)
                "-ac", "1",             # mono
                mp3_path
            ],
            capture_output=True,
            check=True
        )
        
        mp3_size = os.path.getsize(mp3_path) / (1024 * 1024)
        logger.info(f"Compressed: {mp3_size:.1f} MB")
        return mp3_path
        
    except (subprocess.CalledProcessError, FileNotFoundError) as e:
        logger.warning(f"ffmpeg compression failed: {e}")
        # If ffmpeg not available, try moviepy
        try:
            from moviepy.editor import AudioFileClip
            logger.info("Using moviepy for compression...")
            clip = AudioFileClip(wav_path)
            clip.write_audiofile(mp3_path, fps=16000, nbytes=2, codec='libmp3lame', bitrate='64k',
                                logger=None)
            clip.close()
            mp3_size = os.path.getsize(mp3_path) / (1024 * 1024)
            logger.info(f"Compressed: {mp3_size:.1f} MB")
            return mp3_path
        except Exception as e2:
            logger.warning(f"moviepy compression also failed: {e2}")
            return wav_path  # Fall through to local Whisper


def transcribe(audio_path: str, api_key: str, model_size: str = "small") -> dict:
    """
    Transcribe audio using Groq's Whisper API (cloud, ~5 seconds).
    Falls back to local faster-whisper if Groq fails.
    """
    # Try Groq Whisper API first
    try:
        return _transcribe_groq(audio_path, api_key)
    except Exception as e:
        logger.warning(f"Groq Whisper failed: {e}")
        logger.info("Falling back to local faster-whisper (slower)...")
        return _transcribe_local(audio_path, model_size)


def _transcribe_groq(audio_path: str, api_key: str) -> dict:
    """Transcribe using Groq's cloud Whisper API."""
    client = Groq(api_key=api_key)
    
    # Compress to MP3 if file > 20MB  
    file_size_mb = os.path.getsize(audio_path) / (1024 * 1024)
    upload_path = audio_path
    
    if file_size_mb > 20:
        logger.info(f"Audio is {file_size_mb:.1f} MB (Groq limit: 25 MB)")
        compressed = _compress_audio(audio_path)
        if compressed != audio_path:
            upload_path = compressed
    
    upload_size = os.path.getsize(upload_path) / (1024 * 1024)
    logger.info(f"Uploading {upload_size:.1f} MB to Groq Whisper API...")
    
    with open(upload_path, "rb") as audio_file:
        response = client.audio.transcriptions.create(
            file=audio_file,
            model="whisper-large-v3",
            response_format="verbose_json",
            timestamp_granularities=["segment"],
        )
    
    # Cleanup compressed file
    if upload_path != audio_path and os.path.exists(upload_path):
        os.remove(upload_path)
    
    transcript = response.text.strip()
    
    segments = []
    if hasattr(response, 'segments') and response.segments:
        for seg in response.segments:
            try:
                # Handle both dict and object formats
                if isinstance(seg, dict):
                    s_start = seg.get("start", 0)
                    s_end = seg.get("end", 0)
                    s_text = seg.get("text", "")
                else:
                    s_start = getattr(seg, 'start', 0)
                    s_end = getattr(seg, 'end', 0)
                    s_text = getattr(seg, 'text', "")
                
                segments.append({
                    "start": round(float(s_start), 2),
                    "end": round(float(s_end), 2),
                    "text": str(s_text).strip(),
                })
            except Exception as seg_err:
                logger.debug(f"Skipping segment: {seg_err}")
                continue
    
    duration = segments[-1]["end"] if segments else 0
    word_count = len(transcript.split())
    
    logger.info(f"Groq Whisper complete: {word_count} words, {len(segments)} segments, {duration:.0f}s")
    
    return {
        "text": transcript,
        "word_count": word_count,
        "segments": segments,
        "language": getattr(response, 'language', 'en'),
        "duration": duration,
    }


def _transcribe_local(audio_path: str, model_size: str) -> dict:
    """Fallback: transcribe using local faster-whisper (CPU)."""
    from faster_whisper import WhisperModel
    
    logger.info(f"Loading local faster-whisper: {model_size} (CPU) — this may take a few minutes...")
    model = WhisperModel(model_size, device="cpu", compute_type="int8")
    
    segments_gen, info = model.transcribe(audio_path, beam_size=5, word_timestamps=True)
    
    full_text = []
    segments = []
    
    for seg in segments_gen:
        full_text.append(seg.text.strip())
        segments.append({
            "start": round(seg.start, 2),
            "end": round(seg.end, 2),
            "text": seg.text.strip(),
        })
    
    transcript = " ".join(full_text)
    
    return {
        "text": transcript,
        "word_count": len(transcript.split()),
        "segments": segments,
        "language": info.language,
        "duration": info.duration,
    }
