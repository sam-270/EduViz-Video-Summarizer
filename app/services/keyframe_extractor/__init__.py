"""
Keyframe Extractor service wrapper for EduSummarize.
Wraps the adaptive_dual_pass module to provide a clean API for the pipeline.
"""
import os
import json
import shutil
import logging

logger = logging.getLogger(__name__)

# Directory where this package lives
PACKAGE_DIR = os.path.dirname(os.path.abspath(__file__))


def extract_keyframes(
    video_path: str,
    output_dir: str = "summaries/keyframes",
    max_frames: int = 10,
    video_type: str = None,
    skip_outro: int = 25,
) -> list:
    """
    Extract key visual frames from a video using the adaptive dual-pass pipeline.
    
    Args:
        video_path: Path to the video file
        output_dir: Directory to save extracted keyframes
        max_frames: Maximum number of keyframes to extract
        video_type: Override auto-detection (slides/coding/whiteboard/animation/talking_head/pip)
        skip_outro: Seconds to skip from end of video
        
    Returns:
        List of dicts: [{timestamp, frame_index, confidence_score, file_name, video_type}]
    """
    try:
        import torch
        import cv2
        import timm
        from torchvision import transforms
    except ImportError as e:
        logger.error(
            f"Missing dependency for keyframe extraction: {e}. "
            "Install with: pip install torch torchvision timm opencv-python-headless av scikit-learn tqdm"
        )
        return []
    
    # Import the core module
    from app.services.keyframe_extractor import adaptive_dual_pass as adp
    
    model_path = os.path.join(PACKAGE_DIR, "swin_new.pth")
    if not os.path.exists(model_path):
        logger.error(f"AI model not found: {model_path}")
        logger.error("Place swin_new.pth in app/services/keyframe_extractor/")
        return []
    
    if not os.path.exists(video_path):
        logger.error(f"Video not found: {video_path}")
        return []
    
    device = "cuda" if torch.cuda.is_available() else "cpu"
    logger.info(f"Keyframe extraction device: {device}")
    
    logger.info("Loading Swin Vision Transformer...")
    model = timm.create_model('swin_tiny_patch4_window7_224', pretrained=False, num_classes=adp.NUM_CLASSES)
    state = torch.load(model_path, map_location="cpu")
    filtered_state = {
        k: v for k, v in state.items()
        if k in model.state_dict() and model.state_dict()[k].shape == v.shape
    }
    model.load_state_dict(filtered_state, strict=False)
    model.to(device)
    model.eval()
    
    transform = transforms.Compose([
        transforms.Resize((224, 224)),
        transforms.ToTensor(),
        transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225]),
    ])
    
    # Ensure temp directories exist
    adp.clean_directories()
    
    # PASS 0: Detect video type
    vtype, profile, speaker_mask = adp.detect_video_type(
        video_path, model, device, transform, force_type=video_type
    )
    logger.info(f"Video type: {vtype.upper()}")
    
    # PASS 1: Pre-transition capture
    logger.info("Pass 1: Pre-transition capture...")
    kept_records, total_frames, fps = adp.speed_scrape_video(
        video_path, 0, skip_outro,
        profile=profile, speaker_mask=speaker_mask
    )
    logger.info(f"Pass 1 complete: {len(kept_records)} candidates from {total_frames} frames")
    
    # PASS 2 & 3: Content scoring + deduplication
    logger.info("Pass 2-3: Content scoring & deduplication...")
    best_frames = adp.execute_sniper_ai(
        kept_records, model_path, device, model, transform,
        total_frames, max_frames, fps,
        profile=profile, speaker_mask=speaker_mask
    )
    logger.info(f"Selected {len(best_frames)} keyframes")
    
    # Copy final keyframes to output directory
    os.makedirs(output_dir, exist_ok=True)
    
    metadata_list = []
    for order, item in enumerate(best_frames, start=1):
        src_path = item["path"]
        filename = f"{order:02d}_frame_{item['index']:05d}.jpg"
        dst_path = os.path.join(output_dir, filename)
        shutil.copy(src_path, dst_path)
        
        total_seconds = int(item['index'] / fps)
        mins = total_seconds // 60
        secs = total_seconds % 60
        timestamp = f"{mins:02d}:{secs:02d}"
        
        metadata_list.append({
            "timestamp": timestamp,
            "frame_index": item['index'],
            "confidence_score": float(item['conf']),
            "file_name": filename,
            "file_path": dst_path,
            "video_type": vtype
        })
    
    # Save metadata JSON
    metadata_path = os.path.join(output_dir, "keyframes_metadata.json")
    with open(metadata_path, 'w') as f:
        json.dump(metadata_list, f, indent=4)
    
    # Cleanup temp directories
    try:
        if os.path.exists(adp.BASE_TEMP_DIR):
            shutil.rmtree(adp.BASE_TEMP_DIR)
    except Exception:
        pass
    
    logger.info(f"Keyframes saved to: {output_dir}")
    return metadata_list


def format_keyframes_text(metadata: list) -> str:
    """Format keyframe metadata as readable text for the summary output."""
    if not metadata:
        return ""
    
    lines = ["", "🖼️ KEY VISUAL FRAMES", "=" * 40]
    lines.append(f"\n  Extracted {len(metadata)} keyframes (type: {metadata[0].get('video_type', 'auto')})\n")
    
    for item in metadata:
        ts = item.get("timestamp", "??:??")
        fname = item.get("file_name", "")
        conf = item.get("confidence_score", 0)
        lines.append(f"  🎯 [{ts}] {fname} (confidence: {conf:.2f})")
    
    lines.append("\n" + "=" * 40)
    return "\n".join(lines)
