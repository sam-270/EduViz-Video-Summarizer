import os
import argparse
import glob
import math
import shutil
import json
import time
import numpy as np
import cv2
import yt_dlp
import torch
import timm
import av
from PIL import Image
from torchvision import transforms
from torch.utils.data import Dataset, DataLoader
from tqdm import tqdm
from collections import deque
from sklearn.cluster import AgglomerativeClustering
from scipy.spatial.distance import cosine as cosine_distance

# ============================================================================
# CONSTANTS & DEFAULTS
# ============================================================================
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
BASE_TEMP_DIR = os.path.join(SCRIPT_DIR, "temp")
CANDIDATE_FRAMES_DIR = os.path.join(BASE_TEMP_DIR, "candidate_frames")
FINAL_KEYFRAMES_DIR = os.path.join(BASE_TEMP_DIR, "final_keyframes")

DEFAULT_MODEL_PATH = os.path.join(SCRIPT_DIR, "swin_new.pth")
DEFAULT_MAX_FRAMES = 10
NUM_CLASSES = 6

# Multi-label class mapping — matches CSV column order: text, equation, code, diagram, table, slide
CLASS_MAPPING = {
    "text": 0, "equation": 1, "code": 2,
    "diagram": 3, "table": 4, "slide": 5
}
# All classes are educational content — higher sigmoid = more confident about content type
IMPORTANT_CLASS_NAMES = ["text", "equation", "code", "diagram", "table", "slide"]
IMPORTANT_CLASSES = [CLASS_MAPPING[name] for name in IMPORTANT_CLASS_NAMES]

# Dual-Pass Thresholds (defaults — overridden per video type by ADAPTIVE_PROFILES)
SSIM_MOTION_THRESHOLD = 0.85    # SSIM below this (vs prev frame) = major scene change
SSIM_SETTLED_THRESHOLD = 0.93   # SSIM above this (vs prev frame) = scene has settled
RESTING_REQUIRED_FRAMES = 3     # Sequential settled frames before capture
SWIN_CONF_THRESHOLD = 0.15      # Minimum AI confidence to keep a frame
MIN_CAPTURE_GAP_SEC = 3.0       # Minimum seconds between consecutive captures (anti-burst)
PERIODIC_CAPTURE_SEC = 15.0     # Periodic fallback: capture every N seconds regardless of motion
CUMULATIVE_DRIFT_THRESHOLD = 0.75  # Capture when scene drifted significantly from last capture
MIN_CONTENT_SCORE = 1.5            # Minimum content richness to consider a frame useful for summarization

# ============================================================================
# ADAPTIVE PROFILES PER VIDEO TYPE
# ============================================================================
ADAPTIVE_PROFILES = {
    "slides": {
        "ssim_scene_change": 0.80,
        "ssim_settled": 0.93,
        "periodic_sec": 15.0,
        "drift_threshold": 0.75,
        "min_content_score": 1.5,
        "min_capture_gap_sec": 3.0,
        "motion_pause_enabled": False,
        "mask_speaker": False,
        "margin_threshold": 0.75,
        "absolute_score_threshold": 8.0,
    },
    "coding": {
        "ssim_scene_change": 0.85,
        "ssim_settled": 0.93,
        "periodic_sec": 20.0,
        "drift_threshold": 0.80,
        "min_content_score": 1.0,
        "min_capture_gap_sec": 5.0,
        "motion_pause_enabled": False,
        "mask_speaker": False,
        "margin_threshold": 0.75,
        "absolute_score_threshold": 8.0,
    },
    "whiteboard": {
        "ssim_scene_change": 0.88,
        "ssim_settled": 0.93,
        "periodic_sec": 12.0,
        "drift_threshold": 0.70,
        "min_content_score": 0.8,
        "min_capture_gap_sec": 4.0,
        "motion_pause_enabled": True,
        "mask_speaker": True,
        "margin_threshold": 0.60,
        "absolute_score_threshold": 6.0,
        "min_coverage_ratio": 0.5,
    },
    "animation": {
        "ssim_scene_change": 0.70,
        "ssim_settled": 0.90,
        "periodic_sec": 8.0,
        "drift_threshold": 0.60,
        "min_content_score": 0.5,
        "min_capture_gap_sec": 3.0,
        "motion_pause_enabled": False,
        "mask_speaker": False,
        "margin_threshold": 0.60,
        "absolute_score_threshold": 6.0,
    },
    "talking_head": {
        "ssim_scene_change": 0.80,
        "ssim_settled": 0.93,
        "periodic_sec": 20.0,
        "drift_threshold": 0.75,
        "min_content_score": 2.0,
        "min_capture_gap_sec": 5.0,
        "motion_pause_enabled": False,
        "mask_speaker": True,
        "margin_threshold": 0.30,
        "absolute_score_threshold": 3.5,
    },
    "pip": {
        "ssim_scene_change": 0.82,
        "ssim_settled": 0.93,
        "periodic_sec": 15.0,
        "drift_threshold": 0.75,
        "min_content_score": 1.5,
        "min_capture_gap_sec": 3.0,
        "motion_pause_enabled": False,
        "mask_speaker": True,
        "margin_threshold": 0.60,
        "absolute_score_threshold": 6.5,
    },
}

# ============================================================================
# HELPER FUNCTIONS
# ============================================================================
def clean_directories():
    print(f"[OK] Clearing temporary directories in {BASE_TEMP_DIR}...")
    for d in [CANDIDATE_FRAMES_DIR, FINAL_KEYFRAMES_DIR]:
        if os.path.exists(d):
            shutil.rmtree(d)
        os.makedirs(d)

def download_video(url):
    """
    Download a video from a URL (YouTube, etc.) using yt-dlp.
    Returns the path to the downloaded video file.
    """
    output_dir = os.path.join(SCRIPT_DIR, "input_videos")
    os.makedirs(output_dir, exist_ok=True)
    
    output_template = os.path.join(output_dir, '%(title)s.%(ext)s')
    
    ydl_opts = {
        'format': 'bestvideo[height<=720][ext=mp4]+bestaudio[ext=m4a]/best[height<=720][ext=mp4]/best',
        'outtmpl': output_template,
        'quiet': False,
        'no_warnings': False,
        'concurrent_fragment_downloads': 10,
        'source_address': '0.0.0.0', # Force IPv4
        'http_headers': {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36',
        }
    }
    
    print(f"[INFO] Downloading video from URL...")
    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=True)
            filename = ydl.prepare_filename(info)
            # Ensure .mp4 extension after merge
            if not filename.endswith('.mp4'):
                filename = os.path.splitext(filename)[0] + '.mp4'
    except Exception as e:
        print(f"[ERROR] Failed to download video: {e}")
        raise SystemExit(1)
    
    if os.path.exists(filename):
        print(f"[OK] Downloaded: {filename}")
        return filename
    else:
        raise FileNotFoundError(f"Download failed: {filename} not found")

def compute_ssim(img1, img2):
    """
    Compute a lightweight SSIM between two grayscale float32 images using OpenCV.
    Both images must be the same size (e.g., 256x256).
    Returns a value in [0, 1] where 1 = identical.
    """
    C1 = (0.01 * 255) ** 2
    C2 = (0.03 * 255) ** 2

    mu1 = cv2.GaussianBlur(img1, (11, 11), 1.5)
    mu2 = cv2.GaussianBlur(img2, (11, 11), 1.5)

    mu1_sq = mu1 ** 2
    mu2_sq = mu2 ** 2
    mu1_mu2 = mu1 * mu2

    sigma1_sq = cv2.GaussianBlur(img1 ** 2, (11, 11), 1.5) - mu1_sq
    sigma2_sq = cv2.GaussianBlur(img2 ** 2, (11, 11), 1.5) - mu2_sq
    sigma12 = cv2.GaussianBlur(img1 * img2, (11, 11), 1.5) - mu1_mu2

    numerator = (2 * mu1_mu2 + C1) * (2 * sigma12 + C2)
    denominator = (mu1_sq + mu2_sq + C1) * (sigma1_sq + sigma2_sq + C2)

    ssim_map = numerator / denominator
    return float(np.mean(ssim_map))

# ============================================================================
# VIDEO TYPE DETECTION & SPEAKER MASKING
# ============================================================================
def build_speaker_mask(face_locations, width, height, frames_checked):
    """
    Builds a speaker mask from a list of face locations detected during the unified pass.
    Returns (mask, face_ratio, is_pip, face_bbox)
    """
    face_ratio = len(face_locations) / max(1, frames_checked)
    
    if face_ratio < 0.3 or len(face_locations) < 3:
        return None, face_ratio, False, None
    
    # Find the median face position (robust to outliers)
    face_arr = np.array(face_locations)
    median_x = int(np.median(face_arr[:, 0]))
    median_y = int(np.median(face_arr[:, 1]))
    median_w = int(np.median(face_arr[:, 2]))
    median_h = int(np.median(face_arr[:, 3]))
    
    # Expand region by 50% to cover head + shoulders
    expand = 0.5
    ex = max(0, int(median_x - median_w * expand))
    ey = max(0, int(median_y - median_h * expand))
    ew = min(width, int(median_x + median_w * (1 + expand))) - ex
    eh = min(height, int(median_y + median_h * (1 + expand * 1.5))) - ey
    
    # PiP detection: face is in a corner and occupies < 25% of frame area
    face_area_ratio = (ew * eh) / (width * height)
    cx, cy = ex + ew // 2, ey + eh // 2
    in_corner = (cx < width * 0.3 or cx > width * 0.7) and (cy < height * 0.3 or cy > height * 0.7)
    is_pip = in_corner and face_area_ratio < 0.25
    
    # Create mask: 255 = content area, 0 = speaker area
    mask = np.ones((height, width), dtype=np.uint8) * 255
    mask[ey:ey+eh, ex:ex+ew] = 0
    
    face_bbox = (ex, ey, ew, eh)
    
    return mask, face_ratio, is_pip, face_bbox

def detect_video_type(video_path, model, device, transform, num_samples=20, force_type=None):
    """
    Auto-detect the type of educational video by sampling frames and analyzing:
    - Face presence and position (speaker, PiP)
    - Edge density patterns (content richness)
    - Inter-frame motion patterns (slides vs coding vs animation)
    - Edge growth patterns (whiteboard detection)
    - Swin Transformer predictions (Text, Code, Diagram, Speaker)
    
    If force_type is provided, the statistics are still gathered (to build the speaker mask),
    but the final type classification is overridden.
    
    Returns: (video_type_str, profile_dict, speaker_mask_or_None)
    """
    print("\\n" + "="*70)
    print("PASS 0: AUTO-DETECTING VIDEO TYPE")
    print("="*70)
    
    # Step 1: Unified Pass (Speaker + Content Analysis)
    print("[INFO] Analyzing speaker presence, motion, and content patterns in a single pass...")
    
    face_cascade_path = cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
    face_cascade = cv2.CascadeClassifier(face_cascade_path)
    
    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        print("[ERROR] Cannot open video for detection.")
        return "slides", ADAPTIVE_PROFILES["slides"], None
        
    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    cap.release()
    
    # Avoid using cv2.VideoCapture.set(PROP_POS_FRAMES) on long downloaded MP4s as it hangs indefinitely.
    # Instead, calculate 20 distinct time-stamps and use a single rapid FFmpeg process to extract them.
    duration_sec = total_frames / fps
    sample_timestamps = np.linspace(0, max(0.1, duration_sec - 1.0), num_samples)
    
    probe_dir = os.path.join(BASE_TEMP_DIR, "probe_frames")
    os.makedirs(probe_dir, exist_ok=True)
    
    print(f"[INFO] Extracting {num_samples} probe frames via FFmpeg...")
    
    ffmpeg_cmd = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", video_path]
    
    # We build a complex filtergraph to select frames at specifically calculated seconds
    select_filters = "+".join([f"gte(t,{ts:.2f})" for ts in sample_timestamps])
    ffmpeg_cmd.extend(["-vf", f"select='{select_filters}'", "-vsync", "0", "-vframes", str(num_samples)])
    
    out_pattern = os.path.join(probe_dir, "probe_%03d.jpg")
    ffmpeg_cmd.append(out_pattern)
    
    try:
        import subprocess
        subprocess.run(ffmpeg_cmd, check=True, capture_output=True)
    except Exception as e:
        print(f"[ERROR] FFmpeg probe extraction failed: {e}")
    
    sampled_frames = [] # Store raw frames for the Swin Probe
    face_locations = []
    edge_densities = []
    ssim_values = []       
    edge_growths = []      
    prev_gray = None
    prev_edges = None
    samples_collected = 0
    
    # Read the rapidly extracted frames back into OpenCV for the measurement loop
    for idx in range(1, num_samples + 1):
        probe_path = os.path.join(probe_dir, f"probe_{idx:03d}.jpg")
        if not os.path.exists(probe_path):
            continue
            
        img = cv2.imread(probe_path)
        if img is None:
            continue
            
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        
        # A. Face/Speaker Detection
        faces = face_cascade.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=5, minSize=(50, 50))
        if len(faces) > 0:
            largest = max(faces, key=lambda f: f[2] * f[3])
            face_locations.append(tuple(largest))
            
        # Store full color frame for AI Probe
        img_rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
        pil_img = Image.fromarray(img_rgb)
        sampled_frames.append(pil_img)
        
        # B. Content Analysis (Edge density)
        edges = cv2.Canny(gray, 50, 150)
        edge_density = np.sum(edges > 0) / edges.size * 100
        edge_densities.append(edge_density)
        
        # C. Motion Analysis (SSIM and Edge Growth)
        gray_small = cv2.resize(gray, (256, 256)).astype(np.float32)
        if prev_gray is not None:
            ssim_val = compute_ssim(prev_gray, gray_small)
            ssim_values.append(ssim_val)
        if prev_edges is not None:
            # Edge growth: new edges appearing that weren't in previous frame
            prev_resized = cv2.resize(prev_edges, (edges.shape[1], edges.shape[0]))
            new_edges = np.sum((edges > 0) & (prev_resized == 0)) / edges.size * 100
            edge_growths.append(new_edges)
        
        prev_gray = gray_small
        prev_edges = edges.copy()
        samples_collected += 1
        
    # Clean up the FFmpeg probe directory
    try:
        import shutil
        shutil.rmtree(probe_dir)
    except Exception:
        pass
    
    # Step 2: Build the mathematical thresholds
    speaker_mask, face_ratio, is_pip, face_bbox = build_speaker_mask(face_locations, width, height, samples_collected)
    
    if face_bbox:
        print(f"[INFO] Face detected in {face_ratio*100:.0f}% of samples, "
              f"PiP layout: {is_pip}, region: {face_bbox}")
    else:
        print(f"[INFO] No consistent face detected (ratio: {face_ratio*100:.0f}%)")
    
    # Step 3: Classify based on statistics
    avg_edge_density = np.mean(edge_densities) if edge_densities else 0
    avg_ssim = np.mean(ssim_values) if ssim_values else 1.0
    avg_edge_growth = np.mean(edge_growths) if edge_growths else 0
    ssim_std = np.std(ssim_values) if len(ssim_values) > 1 else 0
    
    print(f"[INFO] Stats: avg_edge={avg_edge_density:.2f}%, avg_ssim={avg_ssim:.3f}, "
          f"ssim_std={ssim_std:.3f}, avg_edge_growth={avg_edge_growth:.3f}%, "
          f"face_ratio={face_ratio:.2f}")
          
    # Step 4: THE SWIN PROBE
    # Pass the sampled frames through the AI to check educational class distribution
    print("[INFO] Passing samples through Swin AI Probe for category strictness...")
    class_counts = {c: 0 for c in CLASS_MAPPING.keys()}
    
    # Process frames mathematically through transformation pipeline
    if len(sampled_frames) > 0 and transform and model:
        tensor_batch = torch.stack([transform(img) for img in sampled_frames]).to(device)
        with torch.no_grad():
            outputs = model(tensor_batch)
            probs = torch.sigmoid(outputs)  # Multi-label: sigmoid, not softmax
            preds = torch.argmax(probs, dim=1).cpu().numpy()
            
            # Map predictions back to string labels
            idx_to_class = {v: k for k, v in CLASS_MAPPING.items()}
            for p in preds:
                class_name = idx_to_class.get(int(p), "text")
                class_counts[class_name] += 1
                
        print(f"[INFO] AI Probe Classes: {class_counts}")
    
    # Step 5: Advanced Decision Tree based on 6-Tier Logic
    video_type = "slides"  # default
    
    if force_type:
        video_type = force_type
        print(f"[INFO] Skipping classification tree. Using forced type: {video_type.upper()}")
    else:
        # Calculate tier logic thresholds (using actual model class names)
        prob_speaker = 0.0  # No speaker class in model — use face_ratio from OpenCV instead
        prob_code = class_counts.get("code", 0) / max(1, len(sampled_frames))
        prob_math = (class_counts.get("equation", 0) + class_counts.get("diagram", 0)) / max(1, len(sampled_frames))
        prob_slide = (class_counts.get("slide", 0) + class_counts.get("text", 0)) / max(1, len(sampled_frames))
        
        if is_pip:
            video_type = "pip"
        elif prob_code > 0.5:
            # Tier 3 (Screen-Based / Coding): AI decisively sees code on the majority of frames
            video_type = "coding"
        elif face_ratio > 0.6:
            # Tier 1 (Instructor-Centric / Talking Head): OpenCV sees a face constantly
            video_type = "talking_head"
        elif face_ratio > 0.3 and prob_math > 0.2 and avg_edge_growth > 0.2:
            # Tier 1B (Instructor-Centric / Whiteboard): Human on screen + Math/Diagrams + Edges are actively growing
            video_type = "whiteboard"
        elif prob_math > 0.4 and face_ratio < 0.2:
            # Tier 4 (Visual-Story / Animation): Diagrams/illustrations without a consistent human presence
            video_type = "animation"
        elif prob_slide > 0.4 or ssim_std > 0.10:
            # Tier 2 (Presentation-Centric / Slides): AI sees presentation slides OR high SSIM variance (meaning snappy transitions)
            video_type = "slides"
        elif face_ratio > 0.5 and avg_edge_density < 3.0:
            # Fallback 1: Face is visible, very little text/edges
            video_type = "talking_head"
        elif avg_ssim > 0.90 and avg_edge_density > 3.0:
            # Fallback 2: Screen is extremely static, high edge count (e.g. static UI, coding without AI code trigger)
            video_type = "coding"
        else:
            # Default fallback
            video_type = "slides"
    
    profile = ADAPTIVE_PROFILES[video_type]
    
    # Determine if speaker masking should be applied
    effective_mask = speaker_mask if profile.get("mask_speaker", False) else None
    
    print(f"[OK] Detected video type: {video_type.upper()}")
    print(f"     Profile: scene_change={profile['ssim_scene_change']}, "
          f"periodic={profile['periodic_sec']}s, "
          f"drift={profile['drift_threshold']}, "
          f"min_content={profile['min_content_score']}")
    if effective_mask is not None:
        print(f"     Speaker masking: ENABLED")
    if profile.get("motion_pause_enabled"):
        print(f"     Motion-pause capture: ENABLED (whiteboard mode)")
    
    return video_type, profile, effective_mask

def compute_content_score(image_path, speaker_mask=None):
    """
    Compute a content richness score for a frame image (ENHANCED).
    Higher score = more text/code/diagram content = better for summarization.
    Uses edge density + text detection + gradient variance + contrast.
    Optional speaker_mask to ignore speaker regions.
    Returns a float score (typically 0-15+).
    """
    img = cv2.imread(image_path)
    if img is None:
        return 0.0
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    
    # Apply speaker mask if provided
    if speaker_mask is not None:
        mask_resized = cv2.resize(speaker_mask, (gray.shape[1], gray.shape[0]))
        gray = cv2.bitwise_and(gray, mask_resized)
        # Calculate effective area (non-masked pixels) for normalization
        effective_pixels = np.sum(mask_resized > 0)
    else:
        effective_pixels = gray.size
    
    if effective_pixels == 0:
        return 0.0
    
    # 1. Edge density (Canny) — measures structural detail
    edges = cv2.Canny(gray, 50, 150)
    edge_density = np.sum(edges > 0) / effective_pixels * 100
    
    # 2. Text-like region detection (adaptive thresholding finds text strokes)
    binary = cv2.adaptiveThreshold(
        gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY_INV, 15, 5
    )
    if speaker_mask is not None:
        binary = cv2.bitwise_and(binary, mask_resized)
    text_area = np.sum(binary > 0) / effective_pixels * 100
    
    # 3. Gradient variance — captures fine text strokes better than edges alone
    grad_x = cv2.Sobel(gray, cv2.CV_64F, 1, 0, ksize=3)
    grad_y = cv2.Sobel(gray, cv2.CV_64F, 0, 1, ksize=3)
    gradient_magnitude = np.sqrt(grad_x**2 + grad_y**2)
    gradient_var = np.var(gradient_magnitude) / 1000.0  # Normalize to similar scale
    
    # 4. Contrast analysis — high contrast = likely content
    contrast = float(np.std(gray)) / 30.0  # Normalize: ~0-3 range
    
    # Combined score: weighted sum
    score = (edge_density * 0.8 + text_area * 0.4 + 
             gradient_var * 0.3 + contrast * 0.2)
    return score


class FrameDataset(Dataset):
    def __init__(self, records, transform=None):
        self.records = records
        self.transform = transform

    def __len__(self):
        return len(self.records)

    def __getitem__(self, idx):
        path, frame_index = self.records[idx]
        image = Image.open(path).convert('RGB')
        if self.transform:
            image = self.transform(image)
        return image, path, frame_index

# ============================================================================
# PASS 1: PRE-TRANSITION CAPTURE (COMPLETE SLIDES)
# ============================================================================
def speed_scrape_video(video_path, intro_sec, outro_sec, profile=None, speaker_mask=None, sample_rate=1.5):
    """
    PASS 1: Captures exactly 1 best frame per second.
    """
    if profile is None:
        profile = ADAPTIVE_PROFILES["slides"]
    
    print("\n" + "="*70)
    print("PASS 1: 1-FRAME-PER-SECOND CAPTURE")
    print("="*70)
    
    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        raise ValueError(f"Could not open video: {video_path}")
        
    fps = cap.get(cv2.CAP_PROP_FPS)
    if not fps or fps <= 0: fps = 30.0
    
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    video_width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    video_height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    video_minutes = total_frames / fps / 60.0
    
    intro_frames = int(intro_sec * fps)
    outro_frames = int(outro_sec * fps)
    
    frames_per_sec = int(fps)
    # We will sample 3-4 frames per second to find the best one, saving processing time
    sample_interval = max(1, frames_per_sec // 4) 
    
    print(f"[INFO] Fast-scanning {total_frames} frames ({total_frames/fps:.1f}s). Extracting 1 frame per sec...")
    
    kept_records = []
    
    mask_small = None
    if speaker_mask is not None:
        mask_small = cv2.resize(speaker_mask, (256, 256)).astype(np.float32) / 255.0

    current_sec = -1
    best_frame_img = None
    best_frame_idx = -1
    best_frame_score = -1
    
    def evaluate_frame_basic_score(gray):
        # A fast approximation of content richness + sharpness
        blur_score = cv2.Laplacian(gray, cv2.CV_64F).var()
        gray_small = cv2.resize(gray, (256, 256))
        
        if mask_small is not None:
            gray_small = (gray_small * mask_small).astype(np.uint8)
            
        edges = cv2.Canny(gray_small, 50, 150)
        edge_density = np.sum(edges > 0)
        
        # Combine sharpness and edge density
        # Weight them so blur (which can vary wildly) doesn't completely overpower edge density
        return (blur_score * 0.1) + edge_density

    def save_best_frame():
        nonlocal best_frame_img, best_frame_idx, kept_records
        if best_frame_img is not None:
            frame_path = os.path.join(CANDIDATE_FRAMES_DIR, f"frame_{best_frame_idx:05d}.jpg")
            cv2.imwrite(frame_path, best_frame_img)
            kept_records.append((frame_path, best_frame_idx))

    with tqdm(total=total_frames, desc="Pass 1: 1 FPS Scan") as pbar:
        for frame_idx in range(total_frames):
            ret = cap.grab()
            if not ret:
                break
                
            pbar.update(1)
            
            if intro_frames <= frame_idx < (total_frames - outro_frames):
                sec_index = int(frame_idx // fps)
                
                if sec_index > current_sec:
                    # We crossed into a new second. Save the best frame from the previous second.
                    if current_sec >= 0:
                        save_best_frame()
                    
                    # Reset tracking for the new second
                    current_sec = sec_index
                    best_frame_img = None
                    best_frame_idx = -1
                    best_frame_score = -1
                
                # Check 3-4 evenly spaced frames per second
                if frame_idx % sample_interval == 0:
                    ret, img_np = cap.retrieve()
                    if not ret:
                        continue
                        
                    gray = cv2.cvtColor(img_np, cv2.COLOR_BGR2GRAY)
                    score = evaluate_frame_basic_score(gray)
                    
                    if score > best_frame_score:
                        best_frame_score = score
                        best_frame_img = img_np
                        best_frame_idx = frame_idx

    # Save the last monitored second
    save_best_frame()
            
    cap.release()
    
    print(f"[OK] Reduced {total_frames} frames to {len(kept_records)} candidates (Exactly 1 per sec max)")
    return kept_records, total_frames, fps

# ============================================================================
# PASS 2 & 3: CONTENT-FIRST SELECTION & DEDUPLICATION
# ============================================================================
def execute_sniper_ai(kept_records, model_path, device, model, transform, total_frames, user_max_frames, fps, profile=None, speaker_mask=None):
    if not kept_records:
        return []
    
    if profile is None:
        profile = ADAPTIVE_PROFILES["slides"]
    
    min_content = profile.get("min_content_score", MIN_CONTENT_SCORE)
    video_minutes = total_frames / fps / 60.0
    
    # Phase 6: Dynamic Coverage Floors (Balanced Edition)
    # Balanced: 0.8 pkf/min -> max(4, mins*0.8)
    dynamic_target = max(4, int(video_minutes * 0.8))
    # Still respect user's max frames if it's exceptionally high, but prioritize dynamic
    max_output = max(dynamic_target, user_max_frames)
    
    print(f"[INFO] Video length: {video_minutes:.1f} mins. Dynamic Coverage Target: {max_output} keyframes.")
        
    print("\\n" + "="*70)
    print("PASS 2: CONTENT SCORING & AI CLASSIFICATION")
    print("="*70)
    
    # --- Step 1: Score ALL candidates by content richness ---
    print("[INFO] Scoring all candidates by content richness...")
    
    import concurrent.futures
    
    def _score_one(args):
        path, frame_idx = args
        cscore = compute_content_score(path, speaker_mask=speaker_mask)
        ts = frame_idx / fps
        return {
            "path": path, "index": frame_idx, "content_score": cscore,
            "timestamp": f"{int(ts//60):02d}:{int(ts%60):02d}"
        }
    
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        all_scored = list(pool.map(_score_one, kept_records))
    
    # Sort by content score (highest first)
    all_scored.sort(key=lambda x: x["content_score"], reverse=True)
    
    # Show content score distribution
    scores = [x["content_score"] for x in all_scored]
    if not scores:
        print("[WARN] No candidate frames to process.")
        return []
        
    print(f"[INFO] Content scores: min={min(scores):.2f}, max={max(scores):.2f}, "
          f"mean={np.mean(scores):.2f}, median={np.median(scores):.2f}")
    
    # --- PHASE 2: Ten-Second Compression (Pre-Swin) ---
    # Divide each minute into 6 blocks of 10 seconds.
    # We will pick the top 2 frames from each 10-second block based on content score.
    # The output will be exactly 12 candidate frames per minute.
    
    compressed_candidates = {}
    for cand in all_scored:
        ts = cand["index"] / fps
        min_idx = int(ts // 60)
        block_idx = int((ts % 60) // 10)  # 6 blocks per minute (0 to 5)
        
        if min_idx not in compressed_candidates:
            compressed_candidates[min_idx] = {}
        if block_idx not in compressed_candidates[min_idx]:
            compressed_candidates[min_idx][block_idx] = []
            
        compressed_candidates[min_idx][block_idx].append(cand)
        
    content_rich = []
    for min_idx in sorted(compressed_candidates.keys()):
        for block_idx in sorted(compressed_candidates[min_idx].keys()):
            # Sort the 10-second block by content score (highest first)
            block_cands = sorted(compressed_candidates[min_idx][block_idx], key=lambda x: x["content_score"], reverse=True)
            # Pick the top 2 frames from this block
            content_rich.extend(block_cands[:2])
            
    print(f"[OK] Compressed to {len(content_rich)} candidates (Max 2 frames per 10-second block, 12 per min)")
    
    if len(content_rich) == 0:
        print("[WARN] No candidates found! Returning empty.")
        return []
    
    # --- Step 2: AI classification (used as bonus signal, NOT as a gate) ---
    print("[INFO] Running AI classification for bonus scoring...")
    
    model.eval()
    
    # Process content-rich frames through AI
    content_records = [(x["path"], x["index"]) for x in content_rich]
    dataset = FrameDataset(content_records, transform=transform)
    dataloader = DataLoader(dataset, batch_size=32, shuffle=False, num_workers=2)
    
    ai_scores = {}
    embeddings_dict = {}
    
    # Build O(1) lookup for fast candidate matching (once, outside the loop)
    path_to_cand = {c["path"]: c for c in content_rich}
    
    with torch.no_grad():
        # Store the original classification head to use it separately
        og_head = model.head
        
        for images, batch_paths, _ in tqdm(dataloader, desc="AI Classification"):
            images = images.to(device)
            
            # 1. Temporarily replace head with Identity to grab the pooled feature embeddings
            model.head = torch.nn.Identity()
            raw_embeds = model(images)
            embeds = raw_embeds.cpu().numpy()
            
            # CRITICAL: SciPy cosine_distance requires strictly 1-D arrays
            # Depending on spatial resolution, Swin might output (batch, 768). 
            # We flatten each individual embedding locally in the loop below.
            
            # 2. Pass the extracted embeddings into the original head to get classification scores
            outputs = og_head(raw_embeds)
            # MULTI-LABEL: use sigmoid, NOT softmax (each class is independent binary)
            probs = torch.sigmoid(outputs)
            # AI confidence = max sigmoid score across all classes (how confident the model is about ANY label)
            conf_scores = probs.max(dim=1).values.cpu().numpy()
            
            for path, score, prob_row, emb in zip(batch_paths, conf_scores, probs, embeds):
                ai_scores[path] = float(score)
                
                # Multi-label: find the dominant class (highest sigmoid)
                pred_idx = int(torch.argmax(prob_row))
                idx_to_class = {v: k for k, v in CLASS_MAPPING.items()}
                pred_class_name = idx_to_class.get(pred_idx, "text")
                
                if path in path_to_cand:
                    path_to_cand[path]["pred_class"] = pred_class_name
                    # Store all per-class probabilities for downstream use
                    path_to_cand[path]["pred_class_probs"] = {
                        idx_to_class[i]: float(prob_row[i]) for i in range(len(prob_row))
                    }
                        
                embeddings_dict[path] = emb.flatten()
                
        # Restore the original head just in case
        model.head = og_head
    
    # Add AI scores and embeddings to scored candidates
    for cand in content_rich:
        cand["ai_conf"] = ai_scores.get(cand["path"], 0.0)
        cand["embedding"] = embeddings_dict.get(cand["path"], np.zeros(768))
        # Combined score: AI confidence of educational value (PRIMARY: 2.5x) + edge richness (SECONDARY: 0.5x)
        # This guarantees mathematical slides, code, and diagrams completely outrank visually busy transition slides
        cand["combined_score"] = cand["ai_conf"] * 2.5 + cand["content_score"] * 0.5
    
    # Re-sort by combined score
    content_rich.sort(key=lambda x: x["combined_score"], reverse=True)
    
    print(f"[OK] Top 5 frames by combined score:")
    for c in content_rich[:5]:
        print(f"     frame_{c['index']:05d} at {c['timestamp']} "
              f"(content: {c['content_score']:.2f}, AI: {c['ai_conf']:.2f}, combined: {c['combined_score']:.2f})")
    
    # --- Step 3: Margin-Based Final Selection (Max 1 per min) ---
    print("\n" + "="*70)
    print("PASS 3: MARGIN-BASED FINAL SELECTION (Max 1 frame/min)")
    print("="*70)
    
    # Intro/Outro filtering
    clip_margin = min(30.0 * fps, total_frames * 0.02)
    
    selected_final = []
    
    # Group the Swin-scored candidates back into full minutes
    # Assuming content_rich originally had up to 12 frames per minute
    minute_groups = {}
    for cand in content_rich:
        if cand["index"] < clip_margin or cand["index"] > (total_frames - clip_margin):
            continue
            
        ts = cand["index"] / fps
        min_idx = int(ts // 60)
        if min_idx not in minute_groups:
            minute_groups[min_idx] = []
        minute_groups[min_idx].append(cand)
        
    # Process each minute block individually to find the standalone winner
    for min_idx in sorted(minute_groups.keys()):
        cands = minute_groups[min_idx]
        
        # Rank the candidates by their final AI + CV combined educational score
        cands.sort(key=lambda x: x["combined_score"], reverse=True)
        
        top_cand = cands[0]
        margin = 0.0
        
        margin_threshold = profile.get("margin_threshold", 0.75) if profile else 0.75
        absolute_score_threshold = profile.get("absolute_score_threshold", 8.0) if profile else 8.0
        
        # Rule of Final Selection: The highest frame must be CLEARLY superior.
        # Strong educational signal -> 1 frame. Ambiguous noise -> 0 frames.
        if len(cands) > 1:
            second_best = cands[1]
            margin = top_cand["combined_score"] - second_best["combined_score"]
            # To be extracted, it must clearly beat the #2 frame by the margin.
            # Using adaptive margin as the significant difference threshold, or a very high total score.
            if margin >= margin_threshold or top_cand["combined_score"] >= absolute_score_threshold:
                selected_final.append(top_cand)
                print(f"[SELECTED] Seg {min_idx}m: frame_{top_cand['index']:05d} at {top_cand['timestamp']} "
                      f"(combined: {top_cand['combined_score']:.2f} | Margin: {margin:.2f} | Rank: 1/Max)")
            else:
                second_score_str = f"{second_best['combined_score']:.2f}"
                print(f"[REJECTED] Seg {min_idx}m: top frame (combined: {top_cand['combined_score']:.2f}) "
                      f"failed margin test vs 2nd ({second_score_str} | Margin: {margin:.2f}). No frame extracted.")
        else:
            # If only 1 block bypassed the scoring in the entire minute (rare)
            sole_candidate_thresh = max(3.0, absolute_score_threshold - 2.0)
            if top_cand["combined_score"] >= sole_candidate_thresh:
                selected_final.append(top_cand)
                print(f"[SELECTED] Seg {min_idx}m: frame_{top_cand['index']:05d} at {top_cand['timestamp']} "
                      f"(combined: {top_cand['combined_score']:.2f} | Sole candidate)")
            else:
                print(f"[REJECTED] Seg {min_idx}m: sole candidate weak ({top_cand['combined_score']:.2f}).")
    
    # Final sort by timeline
    selected_final.sort(key=lambda x: x["index"])
    
    # --- Step 4: Minimum Coverage Fallback (For Gradual Build Videos) ---
    min_coverage_ratio = profile.get("min_coverage_ratio", 0.0) if profile else 0.0
    if min_coverage_ratio > 0.0:
        expected_min = max(1, int(video_minutes * min_coverage_ratio))
        if len(selected_final) < expected_min:
            print(f"\n[INFO] Enforcing minimum coverage for this video type ({len(selected_final)}/{expected_min} extracted)")
            
            # Find minutes that already have a frame selected
            covered_mins = {int(x["index"] / fps // 60) for x in selected_final}
            
            # Get the top candidate from each minute that hasn't been covered
            uncovered_top = []
            for min_idx, cands in minute_groups.items():
                if min_idx not in covered_mins and len(cands) > 0:
                    cands.sort(key=lambda x: x["combined_score"], reverse=True)
                    uncovered_top.append((min_idx, cands[0]))
            
            # Sort these uncovered candidates by score
            uncovered_top.sort(key=lambda x: x[1]["combined_score"], reverse=True)
            
            shortfall = expected_min - len(selected_final)
            added = 0
            for min_idx, cand in uncovered_top:
                if added >= shortfall:
                    break
                selected_final.append(cand)
                print(f"[FALLBACK SELECTED] Seg {min_idx}m: frame_{cand['index']:05d} at {cand['timestamp']} "
                      f"(combined: {cand['combined_score']:.2f} | Enforced Coverage)")
                added += 1
            
    # Re-sort chronologically
    selected_final.sort(key=lambda x: x["index"])
    
    # --- Step 5: Adaptive Global Deduplication ---
    if len(selected_final) > 1:
        print("\n[INFO] Running Adaptive State-Aware Global Deduplication...")
        deduped = [selected_final[0]]
        
        for cand in selected_final[1:]:
            prev_cand = deduped[-1]
            
            # Extract data for logic
            pred_class = cand.get("pred_class", "Background")
            ai_score = 0.0
            if "pred_class_probs" in cand and pred_class in cand["pred_class_probs"]:
                ai_score = cand["pred_class_probs"][pred_class]
            elif "ai_conf" in cand:
                 ai_score = cand["ai_conf"]
                
            curr_content = cand.get("content_score", 0.0)
            prev_content = prev_cand.get("content_score", 0.0)
            
            # Logic 3: Progressive Content Bypass
            # Check edge growth - if CV score grew by >5%, it's building new content
            if curr_content > (prev_content * 1.05) and curr_content > 2.0:
                print(f"[DEDUP] Kept frame_{cand['index']:05d} (bypassed SSIM due to +5% edge growth)")
                deduped.append(cand)
                continue
                
            # Logic 1: Class-Based Base SSIM Thresholds (multi-label aware)
            if pred_class in ["slide"]:
                base_ssim = 0.90  # Slides look similar, need lower threshold to catch changes
            elif pred_class in ["text"]:
                base_ssim = 0.92  # Text-heavy frames need moderate differentiation
            else:  # equation, diagram, code, table
                base_ssim = 0.96  # Technical content — keep even very similar frames
                
            # Logic 2: Confidence Awareness Offset
            dynamic_ssim_thresh = base_ssim
            if ai_score > 0.85:
                dynamic_ssim_thresh += 0.02
                print(f"        [AI] High confidence {pred_class} offset applied => SSIM Thresh: {dynamic_ssim_thresh:.2f}")

            # Calculate actual SSIM
            img1 = cv2.imread(prev_cand["path"], cv2.IMREAD_GRAYSCALE)
            img2 = cv2.imread(cand["path"], cv2.IMREAD_GRAYSCALE)
            
            if img1 is not None and img2 is not None:
                img1_resized = cv2.resize(img1, (256, 256)).astype(np.float32)
                img2_resized = cv2.resize(img2, (256, 256)).astype(np.float32)
                similarity = compute_ssim(img1_resized, img2_resized)
                
                if similarity < dynamic_ssim_thresh:
                    deduped.append(cand)
                else:
                    print(f"[DUPLICATE REMOVED] frame_{cand['index']:05d} | "
                          f"Class: {pred_class} (AI: {ai_score:.2f}) | "
                          f"SSIM: {similarity:.3f} >= Thresh: {dynamic_ssim_thresh:.2f}")
            else:
                deduped.append(cand)
                
        selected_final = deduped
    
    # Set confidence for metadata output
    for s in selected_final:
        s["conf"] = s.get("combined_score", s.get("content_score", 0.1))
    
    print(f"\n[OK] Selected {len(selected_final)} high-confidence keyframes")
    return selected_final

# ============================================================================
# MAIN ORCHESTRATOR
# ============================================================================
def main():
    parser = argparse.ArgumentParser(description="EDVIZ V5 Universal Adaptive Pipeline")
    parser.add_argument("--video", type=str, required=True, help="Local video path or YouTube URL")
    parser.add_argument("--frames", type=int, default=10)
    parser.add_argument("--type", type=str, default=None, choices=list(ADAPTIVE_PROFILES.keys()),
                        help="Override auto-detected video type")
    parser.add_argument("--skip-outro", type=int, default=25,
                        help="Seconds to skip from the end of video (default: 25)")
    args = parser.parse_args()

    print("\\n" + "="*70)
    print("EDVIZ PRODUCTION PIPELINE v5.0 (UNIVERSAL ADAPTIVE)")
    print("="*70)
    
    device = "cuda" if torch.cuda.is_available() else "cpu"
    start_time = time.time()
    
    # Auto-detect URLs and download
    video_path = args.video
    if video_path.startswith(('http://', 'https://', 'www.')):
        video_path = download_video(video_path)
    
    if not os.path.exists(video_path):
        print(f"[ERROR] Video not found: {video_path}")
        return
        
    clean_directories()
    
    # Initialize AI Model early for Pass 0 Probe
    print("[INFO] Loading Swin Vision Transformer...")
    model = timm.create_model('swin_tiny_patch4_window7_224', pretrained=False, num_classes=NUM_CLASSES)
    state = torch.load(DEFAULT_MODEL_PATH, map_location="cpu")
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
    
    # PASS 0: Auto-detect video type (or use override)
    video_type, profile, speaker_mask = detect_video_type(video_path, model, device, transform, force_type=args.type)
    
    # PASS 1
    kept_records, total_frames, fps = speed_scrape_video(
        video_path, 0, args.skip_outro, profile=profile, speaker_mask=speaker_mask
    )
    
    # PASS 2 & 3
    best_frames = execute_sniper_ai(
        kept_records, DEFAULT_MODEL_PATH, device, model, transform, total_frames, args.frames, fps,
        profile=profile, speaker_mask=speaker_mask
    )
    
    print("\\n" + "="*70)
    print("STEP 4: FINALIZING OUTPUT")
    print("="*70)
    
    metadata_list = []
    for order, item in enumerate(best_frames, start=1):
        src_path = item["path"]
        filename = f"{order:02d}_frame_{item['index']:05d}.jpg"
        dst_path = os.path.join(FINAL_KEYFRAMES_DIR, filename)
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
            "video_type": video_type
        })
        
    metadata_path = os.path.join(FINAL_KEYFRAMES_DIR, "keyframes_metadata.json")
    with open(metadata_path, 'w') as f:
        json.dump(metadata_list, f, indent=4)
        
    end_time = time.time()
    elapsed_time = end_time - start_time
    mins = int(elapsed_time // 60)
    secs = int(elapsed_time % 60)
        
    print(f"[OK] Extracted {len(best_frames)} keyframes (video type: {video_type}).")
    print(f"[OK] Execution Time: {mins}m {secs}s")

if __name__ == "__main__":
    main()
