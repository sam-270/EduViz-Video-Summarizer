import streamlit as st
import os
import sys
import tempfile
import json

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

st.set_page_config(
    page_title="EduSummarize",
    page_icon="🎓",
    layout="wide",
)

# ================== GLOBAL STYLES ==================
st.markdown("""
<style>

/* ================= BACKGROUND & TYPOGRAPHY ================= */
.stApp {
    background: #0E1117; /* Streamlit native soft dark */
    font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
    color: #E2E8F0;
}

/* Base text elements */
p, li {
    font-size: 1.05rem;
    line-height: 1.7;
    color: #CBD5E1;
}

h1, h2, h3, h4 {
    font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
    font-weight: 600;
    color: #F8FAFC;
    letter-spacing: -0.02em;
}

h2 { border-bottom: 1px solid #334155; padding-bottom: 8px; margin-top: 1.5rem; }
h3 { margin-top: 1.25rem; color: #E2E8F0; }

/* ================= HEADER (Minimalist) ================= */
.hero {
    padding: 30px 0;
    margin-bottom: 25px;
    border-bottom: 1px solid #1E293B;
}

.hero-title {
    font-size: 32px;
    font-weight: 700;
    color: #F8FAFC;
    display: flex;
    align-items: center;
    gap: 12px;
}

.hero-subtitle {
    font-size: 16px;
    color: #94A3B8;
    margin-top: 5px;
}

/* ================= INPUT ELEMENTS ================= */
.stTextInput input,
.stTextArea textarea,
.stSelectbox div[data-baseweb="select"] {
    background-color: #1E293B !important;
    color: #F8FAFC !important;
    border: 1px solid #334155 !important;
    border-radius: 6px !important;
    padding: 8px 12px !important;
    box-shadow: none !important;
}

.stTextInput input:focus,
.stTextArea textarea:focus {
    border: 1px solid #60A5FA !important;
}

[data-testid="stFileUploaderDropzone"] {
    background-color: #1E293B !important;
    border: 1px dashed #475569 !important;
    border-radius: 8px !important;
    padding: 20px !important;
}

/* ================= BUTTONS (Flat, Muted) ================= */
.stButton > button {
    background-color: #1E293B;
    color: #E2E8F0;
    border-radius: 6px;
    border: 1px solid #334155;
    padding: 8px 16px;
    font-weight: 500;
    transition: all 0.2s ease;
    box-shadow: none;
}

.stButton > button:hover {
    background-color: #334155;
    border-color: #475569;
    color: #F8FAFC;
}

/* Primary Button Override */
.stButton > button[data-testid="baseButton-primary"] {
    background-color: #2563EB;
    color: white;
    border: none;
    font-weight: 600;
}
.stButton > button[data-testid="baseButton-primary"]:hover {
    background-color: #1D4ED8;
}
/* ================= KEYFRAMES ================= */
.keyframe-card img {
    border-radius: 8px;
    border: 1px solid #334155;
    transition: transform 0.2s ease;
}

.keyframe-card:hover img {
    border-color: #64748B;
}

/* Timestamp badge */
.ts-badge {
    display: inline-block;
    padding: 2px 10px;
    border-radius: 4px;
    background-color: #1E293B;
    border: 1px solid #334155;
    color: #94A3B8;
    font-size: 12px;
    font-weight: 500;
    font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
    margin-bottom: 5px;
}

/* ================= TIMELINE ================= */
.timeline-container {
    border-left: 2px solid #334155;
    padding-left: 20px;
    margin-left: 10px;
    margin-bottom: 30px;
}
.timeline-item {
    position: relative;
    margin-bottom: 25px;
    background: #111827;
    border: 1px solid #1E293B;
    border-radius: 8px;
    padding: 15px;
    box-shadow: none;
}
.timeline-dot {
    position: absolute;
    left: -26px;
    top: 15px;
    width: 10px;
    height: 10px;
    background: #1E293B;
    border-radius: 50%;
    border: 2px solid #64748B;
}
.ai-badge {
    background-color: #F8FAFC;
    color: #0F172A;
    padding: 4px 12px;
    border-radius: 4px;
    font-size: 12px;
    font-weight: 600;
    display: inline-block;
    margin-bottom: 20px;
    border: 1px solid #E2E8F0;
    letter-spacing: 0.05em;
    text-transform: uppercase;
}
.ai-insight {
    background: transparent;
    color: #64748B;
    padding: 0;
    font-size: 12px;
    margin-top: 8px;
    display: inline-block;
    font-style: italic;
}

/* ================= 3D FLIPPABLE FLASHCARDS ================= */
.flashcard-container {
    perspective: 1000px;
    margin-bottom: 25px;
}
.flashcard {
    position: relative;
    width: 100%;
    min-height: 180px;
    text-align: center;
    transition: transform 0.6s;
    transform-style: preserve-3d;
    cursor: pointer;
}
/* This class is injected via JS to flip the card */
.flashcard.flipped {
    transform: rotateY(180deg);
}
.flashcard-front, .flashcard-back {
    position: absolute;
    width: 100%;
    height: 100%;
    -webkit-backface-visibility: hidden;
    backface-visibility: hidden;
    border-radius: 12px;
    padding: 25px;
    display: flex;
    flex-direction: column;
    justify-content: center;
    align-items: center;
    border: 1px solid #334155;
    box-shadow: 0 4px 6px rgba(0,0,0,0.1);
}
.flashcard-front {
    background-color: #1E293B; /* Slightly warmer gray for the front */
}
.flashcard-back {
    background-color: #111827; /* Darker back */
    transform: rotateY(180deg);
    border-color: #3B82F6; /* Highlight border on answer */
}
.flashcard-front:hover {
    border-color: #475569;
}
.mcq-question {
    font-size: 1.1rem;
    font-weight: 600;
    color: #F8FAFC;
    margin-bottom: 10px;
}
.mcq-hint {
    font-size: 0.85rem;
    color: #94A3B8;
    margin-top: auto;
    font-style: italic;
}
.mcq-answer {
    font-size: 1.2rem;
    font-weight: 700;
    color: #10B981; /* Emerald Green for correct answer */
    margin-bottom: 10px;
}
.mcq-explanation {
    font-size: 0.95rem;
    color: #CBD5E1;
    line-height: 1.5;
}

</style>
""", unsafe_allow_html=True)

# ================= HERO ==================
st.markdown("""
<div class="hero">
    <div class="hero-title">🎓 EduViz</div>
    <div class="hero-subtitle">
        Your AI Study Assistant
    </div>
    <div class="hero-badge">
        AI • Keyframe Extraction • Smart Notes • Visual Roadmaps
    </div>
</div>
""", unsafe_allow_html=True)

# --- SESSION STATE INITIALIZATION ---
if "processed_data" not in st.session_state:
    st.session_state.processed_data = None
if "processing" not in st.session_state:
    st.session_state.processing = False
if "messages" not in st.session_state:
    st.session_state.messages = []
if "video_path" not in st.session_state:
    st.session_state.video_path = None
if "video_start_time" not in st.session_state:
    st.session_state.video_start_time = 0
if "is_youtube" not in st.session_state:
    st.session_state.is_youtube = False

# ================= SIDEBAR ==================
with st.sidebar:
    st.markdown("## ⚙️ Configuration")

    # ─── 0. INSTANT PRE-PROCESSED DEMOS (1-Click Interview Mode) ───
    from app.services import cache as _demo_cache
    _cached_demos = _demo_cache.get_all_cached_videos()
    if _cached_demos:
        st.markdown("### ⚡ Instant Sample Lectures")
        _demo_titles = {d["key"]: d["title"] for d in _cached_demos}
        _selected_demo_key = st.selectbox(
            "Load pre-analyzed lecture:",
            options=[d["key"] for d in _cached_demos],
            format_func=lambda k: _demo_titles[k],
            key="demo_selector",
        )
        if st.button("⚡ Load Sample Lecture", use_container_width=True):
            _loaded = _demo_cache.get_cached_result(_selected_demo_key)
            if _loaded:
                st.session_state.processed_data = _loaded
                st.session_state.messages = []
                st.session_state.video_start_time = 0
                if _selected_demo_key.startswith("yt_"):
                    _yt_id = _selected_demo_key[3:].rsplit("_", 1)[0]
                    st.session_state.video_path = f"https://www.youtube.com/watch?v={_yt_id}"
                    st.session_state.is_youtube = True
                else:
                    st.session_state.video_path = None
                    st.session_state.is_youtube = False
                st.rerun()
        st.markdown("---")
    
    # ─── 1. CORE INPUT ───
    st.subheader("Input Source")
    input_choice = st.radio("Choose source:", ["Local Upload", "YouTube URL"], label_visibility="collapsed")
    
    video_url = ""
    video_file = None
    
    if input_choice == "YouTube URL":
        video_url = st.text_input("🔗 YouTube URL", placeholder="https://youtube.com/watch?v=...")
    else:
        video_file = st.file_uploader("📂 Upload Video", type=["mp4", "mov", "avi", "mkv"])

    st.markdown("") # Spacing
    
    # ─── 2. PRIMARY ACTION BUTTON ───
    # Pinned right below the input so they don't have to scroll past the settings
    if st.button("🚀 Process Video", type="primary", use_container_width=True):
        st.session_state.processing = True
        st.session_state.messages = []

    st.markdown("---")
    
    # ─── 3. ADVANCED SETTINGS (Collapsed) ───
    with st.expander("🎚️ Advanced Parameters"):
        target_words = st.slider("Target Word Count", min_value=100, max_value=1000, value=300, step=50)
        max_keyframes = st.slider("Max Keyframes", min_value=5, max_value=30, value=10, step=5)
        
        video_type_str = st.selectbox("Type of Video", 
            options=["Auto", "Slides", "Coding", "Whiteboard", "Animation", "Talking Head", "PiP"],
            help="Help the AI extract better keyframes by specifying the video type."
        )
        skip_outro = st.number_input(
            "Outro Skip (seconds)", 
            min_value=0, max_value=600, value=25, step=1,
            help="Trim intro/outro logos by skipping the last N seconds during keyframe extraction."
        )

        video_type_map = {
            "Auto": None,
            "Slides": "slides",
            "Coding": "coding",
            "Whiteboard": "whiteboard",
            "Animation": "animation",
            "Talking Head": "talking_head",
            "PiP": "pip"
        }
        video_type = video_type_map[video_type_str]
        
    # ─── 4. FEATURE TOGGLES (Collapsed) ───
    with st.expander("🚩 AI Features Toggles"):
        gen_summary = st.checkbox("Summary + Timestamps", value=True)
        gen_mcqs = st.checkbox("Generate MCQs", value=True)
        gen_formulas = st.checkbox("Extract Formulas", value=True)
        gen_concept_map = st.checkbox("Generate Concept Map", value=True)
        gen_keyframes = st.checkbox("Extract Keyframes", value=True)

    # ─── 5. PDF & EXPORTS (Collapsed) ───
    with st.expander("📄 Export Settings & Downloads"):
        pdf_mode = st.radio("PDF Structure Mode", ["Concise (Default)", "Detailed (Appendix)"], 
                            help="Concise: 2-3 page Executive Summary. Detailed: 15+ page deep dive.")
        st.session_state.pdf_mode = "concise" if "Concise" in pdf_mode else "detailed"
        
        st.markdown("---")
        
        if st.session_state.processed_data:
            data = st.session_state.processed_data
            output_path = data.get("output_path", "")
            
            # TXT download
            if output_path and os.path.exists(output_path):
                with open(output_path, "r", encoding="utf-8") as f:
                    st.download_button(
                        "📄 Download Summary (.txt)",
                        f.read(),
                        file_name=os.path.basename(output_path),
                        mime="text/plain",
                        use_container_width=True,
                    )
            
            # ── PDF Export ──
            pdf_path = output_path.replace(".txt", ".pdf") if output_path else ""
            
            # Always show the Generate / Re-generate button
            gen_label = "🔄 Re-generate PDF" if (pdf_path and os.path.exists(pdf_path)) else "📕 Generate PDF"
            if st.button(gen_label, use_container_width=True, type="primary"):
                from app.services import exporter
                if not pdf_path:
                    pdf_path = os.path.join("summaries", "lecture_notes.pdf")
                exporter.export_pdf(
                    output_path=pdf_path,
                    title=data.get("video_title", "Lecture Notes"),
                    summary=data.get("summary", ""),
                    moments=data.get("moments", []),
                    formulas=data.get("formulas", []),
                    cmap_data=data.get("cmap_data", {}),
                    mcqs=data.get("mcqs", []),
                    keyframes_dir=data.get("keyframes_dir"),
                    keyframe_metadata=data.get("keyframe_metadata", []),
                    pdf_mode=st.session_state.get("pdf_mode", "concise")
                )
                st.success(f"✅ PDF generated in **{st.session_state.get('pdf_mode', 'concise')}** mode!")
                st.rerun()
            
            # Show download button if PDF exists on disk
            if pdf_path and os.path.exists(pdf_path):
                with open(pdf_path, "rb") as f:
                    st.download_button(
                        "📥 Download PDF",
                        f.read(),
                        file_name=os.path.basename(pdf_path),
                        mime="application/pdf",
                        use_container_width=True,
                    )
            
            # ── DOCX Export ──
            docx_path = output_path.replace(".txt", ".docx") if output_path else ""
            if st.button("📄 Generate DOCX", use_container_width=True):
                from app.services import exporter
                if not docx_path:
                    docx_path = os.path.join("summaries", "lecture_notes.docx")
                # Build a simple combined text for the DOCX exporter
                combined_text = data.get("summary", "")
                if data.get("formulas"):
                    combined_text += "\n\n## Key Formulas & Definitions\n"
                    for item in data["formulas"]:
                        combined_text += f"\n### [{item.get('type','').upper()}] {item.get('name','')}\n"
                        combined_text += f"{item.get('content','')}\n"
                        if item.get('explanation'):
                            combined_text += f"> {item['explanation']}\n"
                if data.get("mcqs"):
                    combined_text += "\n\n## Multiple Choice Questions\n"
                    for i, mcq in enumerate(data["mcqs"], 1):
                        combined_text += f"\nQ{i}. {mcq.get('question','')}\n"
                        opts = mcq.get("options", {})
                        if isinstance(opts, dict):
                            for k, v in opts.items():
                                combined_text += f"  {k}) {v}\n"
                        combined_text += f"✅ Answer: {mcq.get('answer','')}\n"
                        if mcq.get('explanation'):
                            combined_text += f"  Explanation: {mcq['explanation']}\n"
                exporter.export_docx(
                    content=combined_text,
                    output_path=docx_path,
                    title=data.get("video_title", "Lecture Notes")
                )
                st.success("✅ DOCX generated!")
                st.rerun()
            
            if docx_path and os.path.exists(docx_path):
                with open(docx_path, "rb") as f:
                    st.download_button(
                        "📥 Download DOCX",
                        f.read(),
                        file_name=os.path.basename(docx_path),
                        mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                        use_container_width=True,
                    )
        else:
            st.caption("Process a video first to enable downloads.")

    # ─── 6. CACHE MANAGEMENT ───
    st.markdown("---")
    with st.expander("🗑️ Cache Management"):
        from app.services import cache as result_cache
        cache_dir = result_cache.CACHE_DIR
        if os.path.isdir(cache_dir):
            entries = result_cache.get_all_cached_videos()
            if entries:
                st.caption(f"{len(entries)} cached video(s)")
                for entry in entries:
                    cols = st.columns([8, 2])
                    cols[0].write(f"📄 {entry['title']}")
                    if cols[1].button("🗑️", key=f"del_{entry['key']}", help="Delete this video's cache"):
                        result_cache.delete_cache(entry['key'])
                        st.toast(f"Deleted cache: {entry['title']}", icon="🗑️")
                        st.rerun()
                st.markdown("---")
            else:
                st.caption("Cache is empty.")
        else:
            entries = []
            st.caption("Cache is empty.")
        
        if entries and st.button("🗑️ Clear All Cache", use_container_width=True, type="secondary"):
            count = result_cache.clear_cache()
            st.toast(f"Cleared {count} cached result(s).", icon="🗑️")
            st.rerun()


# ================= PROCESSING LAYER ==================
if st.session_state.processing:
    from app.main import process_video
    from app.services.youtube import is_youtube_url
    from app.services import cache as result_cache
    
    # Resolve video path
    actual_video_path = None
    
    if input_choice == "YouTube URL":
        if not video_url:
            st.error("Please paste a YouTube URL!")
            st.session_state.processing = False
            st.stop()
        actual_video_path = video_url
        st.session_state.is_youtube = True
    else:
        if not video_file:
            st.error("Please upload a video file!")
            st.session_state.processing = False
            st.stop()
        # Save uploaded file to summaries/ so it persists for video player
        os.makedirs("summaries", exist_ok=True)
        save_path = os.path.join("summaries", video_file.name)
        with open(save_path, "wb") as f:
            f.write(video_file.read())
        actual_video_path = save_path
        st.session_state.is_youtube = False
    
    # ── CHECK CACHE FIRST ──
    features_dict = {
        "summary": gen_summary,
        "mcqs": gen_mcqs,
        "formulas": gen_formulas,
        "concept_map": gen_concept_map,
        "keyframes": gen_keyframes,
        "video_type": video_type
    }
    is_yt = input_choice == "YouTube URL"
    cache_key = result_cache.get_cache_key(actual_video_path, is_youtube=is_yt, features=features_dict)
    cached = result_cache.get_cached_result(cache_key)
    
    if cached:
        st.toast("⚡ Loaded from cache — instant!", icon="⚡")
        st.session_state.processed_data = cached
        st.session_state.video_path = actual_video_path
        st.session_state.video_start_time = 0
        st.session_state.processing = False
        st.rerun()
    
    # Determine if we need API calls
    needs_api = gen_summary or gen_mcqs or gen_formulas or gen_concept_map
    
    import time as _time
    _pipeline_start = _time.time()
    
    with st.status("🔄 Processing Video...", expanded=True) as status:
        try:
            result = process_video(
                video_path=actual_video_path,
                target_words=target_words,
                generate_timestamps=gen_summary,
                generate_mcqs=gen_mcqs,
                extract_formulas=gen_formulas,
                generate_concept_map=gen_concept_map,
                extract_keyframes=gen_keyframes,
                max_keyframes=max_keyframes,
                video_type=video_type,
                skip_outro=skip_outro,
                export_pdf=True,
                export_docx=False,
                progress_callback=st.write
            )
            
            _elapsed = _time.time() - _pipeline_start
            _mins = int(_elapsed // 60)
            _secs = int(_elapsed % 60)
            
            st.session_state.processed_data = result
            # Save video path for playback
            st.session_state.video_path = actual_video_path
            st.session_state.video_start_time = 0
            status.update(label=f"✅ Done in {_mins}m {_secs}s", state="complete", expanded=False)
            
            # ── SAVE TO CACHE ──
            result_cache.save_to_cache(cache_key, result)
            
        except Exception as e:
            status.update(label="❌ Processing Failed", state="error")
            st.error(f"Error: {str(e)}")
            import traceback
            st.code(traceback.format_exc())
    
    st.session_state.processing = False
    st.rerun()


# ================= DISPLAY RESULTS ==================
if not st.session_state.processed_data and not st.session_state.processing:
    st.info("👈 Click **⚡ Load Sample Lecture** in the sidebar for an instant 1-second demo, or paste a YouTube URL / upload a video!")

elif st.session_state.processed_data:
    data = st.session_state.processed_data
    
    # ─── 🎬 CINEMA MODE HEADER ───
    title = data.get("video_title", "Lecture Summary")
    st.markdown(f"<h1 style='text-align: center;'>{title}</h1>", unsafe_allow_html=True)
    
    kf_meta = data.get("keyframe_metadata", [])
    vtype = kf_meta[0].get("video_type", "auto").upper() if kf_meta else "UNKNOWN"
    if vtype != "UNKNOWN":
        st.markdown(f'<div class="ai-badge" style="margin: 0 auto 20px auto; display: table;">AI Assessed: {vtype} LECTURE</div>', unsafe_allow_html=True)
    
    # Video Player (Full Width)
    video_path = st.session_state.get("video_path")
    if video_path:
        start_time = st.session_state.get("video_start_time", 0)
        st.video(video_path, start_time=int(start_time))
        
    # Key Timestamps (Chapter Bar)
    moments = data.get("moments", [])
    if moments:
        # Render timestamps horizontally like a chapter bar beneath the video
        st.markdown("""
            <style>
            div[data-testid="column"] button {
                width: 100%;
                border-radius: 20px !important;
                background-color: #1E293B !important;
                border: 1px solid #334155 !important;
                color: #CBD5E1 !important;
                font-size: 0.85rem !important;
                white-space: nowrap;
                overflow: hidden;
                text-overflow: ellipsis;
            }
            div[data-testid="column"] button:hover {
                background-color: #3B82F6 !important;
                border-color: #60A5FA !important;
                color: white !important;
            }
            </style>
        """, unsafe_allow_html=True)
        
        # We can dynamically create columns up to the number of moments (capped at 8 per row)
        chunks = [moments[i:i + 6] for i in range(0, len(moments), 6)]
        for chunk in chunks:
            cols = st.columns(len(chunk))
            for i, m in enumerate(chunk):
                with cols[i]:
                    topic = m.get("title", m.get("topic", ""))
                    raw_ts = m.get("timestamp", 0)
                    ts = m.get("time", "")
                    if not ts:
                        if isinstance(raw_ts, (int, float)):
                            mins = int(raw_ts) // 60
                            secs = int(raw_ts) % 60
                            ts = f"{mins:02d}:{secs:02d}"
                        else:
                            ts = str(raw_ts)
                    if st.button(f"{ts} - {topic}", key=f"ts_hdr_{m.get('id', str(raw_ts)+topic)}"):
                        st.session_state.video_start_time = int(raw_ts) if isinstance(raw_ts, (int, float)) else 0
                        st.rerun()

    # Set up Side-by-Side Study Layout beneath header
    st.markdown("---")
    left_col, right_col = st.columns([4, 6], gap="large")
    
    with left_col:
        # ─── Pinned Tutor ───
        st.markdown(f"### Ask AI Tutor")
            
        # Chat (RAG)
        if data.get("transcript"):
            st.markdown("#### Ask AI Tutor")
            st.caption("Ask questions about this lecture.")
            st.markdown("---")
            
            # 1. Chat input pinned at the top of the chat area
            prompt = st.chat_input("E.g., Can you explain the algorithm mentioned at 2:15?")
            
            if prompt:
                st.session_state.messages.append({"role": "user", "content": prompt})

            st.markdown("<br>", unsafe_allow_html=True) # visual spacing

            # 2. Group messages into Question-Answer pairs so we can reverse their order
            msgs = st.session_state.messages
            pairs = []
            i = 0
            while i < len(msgs):
                if msgs[i]["role"] == "user":
                    if i + 1 < len(msgs) and msgs[i+1]["role"] == "assistant":
                        pairs.append((msgs[i], msgs[i+1]))
                        i += 2
                    else:
                        pairs.append((msgs[i], None))
                        i += 1
                else:
                    pairs.append((None, msgs[i]))
                    i += 1

            # 3. Render pairs in reverse chronological order (Newest at the top)
            for p_user, p_assistant in reversed(pairs):
                if p_user:
                    with st.chat_message("user"):
                        st.markdown(p_user["content"])
                
                if p_assistant:
                    with st.chat_message("assistant"):
                        st.markdown(p_assistant["content"])
                elif p_user and prompt and p_user["content"] == prompt:
                    # Stream new assistant response directly below the new question
                    with st.chat_message("assistant"):
                        from app.services import chat as chat_service
                        from app import config
                        
                        transcript = data.get("transcript", "")
                        api_history = st.session_state.messages[:-1]
                        
                        response_stream = chat_service.ask_question_stream(
                            api_key=config.GROQ_CHAT_API_KEY,
                            model=config.GROQ_CHAT_MODEL,
                            transcript=transcript,
                            chat_history=api_history,
                            user_query=prompt
                        )
                        full_response = st.write_stream(response_stream)
                        # Append to state so it's present on next rerun
                        st.session_state.messages.append({"role": "assistant", "content": full_response})

        # ─── 🃏 Quick Review (Flashcards) ───
        if data.get("mcqs"):
            st.markdown("<br><br>", unsafe_allow_html=True)
            st.markdown("### Quick Review (Flashcards)")
            
            import streamlit.components.v1 as components
            
            # We bundle all flashcards into a single HTML iframe to allow smooth absolute-position JS flipping
            cards_html = """
            <style>
                body { font-family: 'Inter', sans-serif; color: #E2E8F0; margin: 0; padding: 10px; }
                .grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(300px, 1fr)); gap: 20px; }
                .flashcard-container { perspective: 1000px; height: 220px; }
                .flashcard {
                    position: relative; width: 100%; height: 100%;
                    text-align: center; transition: transform 0.6s; transform-style: preserve-3d; cursor: pointer;
                }
                .flashcard.flipped { transform: rotateY(180deg); }
                .front, .back {
                    position: absolute; width: 100%; height: 100%;
                    -webkit-backface-visibility: hidden; backface-visibility: hidden;
                    border-radius: 12px; padding: 20px; display: flex; flex-direction: column;
                    justify-content: center; align-items: center; border: 1px solid #334155; box-sizing: border-box;
                }
                .front { background-color: #1E293B; }
                .back { background-color: #111827; transform: rotateY(180deg); border-color: #3B82F6; }
                .front:hover { border-color: #475569; }
                .q-text { font-size: 1.1rem; font-weight: 600; margin-bottom: 15px; }
                .options { text-align: left; width: 100%; font-size: 0.95rem; color: #CBD5E1; }
                .options div { margin-bottom: 5px; }
                .hint { font-size: 0.8rem; color: #94A3B8; margin-top: auto; font-style: italic; }
                .a-text { font-size: 1.2rem; font-weight: 700; color: #10B981; margin-bottom: 10px; }
                .exp-text { font-size: 0.9rem; color: #CBD5E1; line-height: 1.5; overflow-y: auto; }
            </style>
            <div class="grid">
            """
            
            for i, mcq in enumerate(data["mcqs"]):
                q = mcq["question"].replace('"', '&quot;').replace("'", "&#39;")
                a = mcq.get("answer", "")
                
                ops_html = ""
                for k, v in mcq.get("options", {}).items():
                    safe_v = v.replace('"', '&quot;').replace("'", "&#39;")
                    ops_html += f"<div><b>{k})</b> {safe_v}</div>"
                    if k == a:
                        exact_answer_text = safe_v
                        
                exp = mcq.get("explanation", "").replace('"', '&quot;').replace("'", "&#39;")
                
                cards_html += f"""
                <div class="flashcard-container" onclick="this.children[0].classList.toggle('flipped')">
                    <div class="flashcard">
                        <div class="front">
                            <div class="q-text">Q{i+1}. {q}</div>
                            <div class="options">{ops_html}</div>
                            <div class="hint">Click to flip</div>
                        </div>
                        <div class="back">
                            <div class="a-text">✅ {a}) {exact_answer_text}</div>
                            <div class="exp-text"><b>Explnation:</b> {exp}</div>
                        </div>
                    </div>
                </div>
                """
                
            cards_html += """
            </div>
            """
            
            # Inject native HTML frame allowing full JS rotation
            components.html(cards_html, height=500, scrolling=True)

    with right_col:
        # ─── 📘 The Notion-Like Smart Document ───
        st.markdown(f"## {title}")
        st.markdown("### Interactive Summary")
        
        # ─── INLINE FLOATING KEYFRAMES ───
        summary_text = data.get("summary", "No summary generated.")
        kf_dir = data.get("keyframes_dir", "")
        
        html_doc = """
<style>
.smart-doc { font-family: 'Inter', sans-serif; color: #CBD5E1; line-height: 1.8; font-size: 1.05rem; }
.inline-kf {
    float: right;
    width: 35%;
    min-width: 250px;
    margin: 0 0 15px 25px;
    background: #111827;
    border: 1px solid #334155;
    border-radius: 8px;
    padding: 10px;
    box-shadow: 0 4px 6px rgba(0,0,0,0.1);
    transition: transform 0.3s cubic-bezier(0.175, 0.885, 0.32, 1.275), box-shadow 0.3s ease;
    z-index: 10;
    position: relative;
}
.inline-kf:hover {
    transform: scale(2.4);
    transform-origin: center right;
    box-shadow: 0 20px 25px -5px rgba(0,0,0,0.5), 0 10px 10px -5px rgba(0,0,0,0.4);
    z-index: 1000;
}
.inline-kf img { width: 100%; border-radius: 4px; }
.kf-caption { font-size: 0.8rem; color: #94A3B8; margin-top: 8px; font-family: monospace; display: flex; justify-content: space-between;}
.doc-paragraph { margin-bottom: 1.5rem; text-align: justify; }
.doc-paragraph h2 { font-size: 1.4rem; margin-top: 0; padding-top: 0; color: #F8FAFC; }
.doc-paragraph h3 { font-size: 1.2rem; margin-top: 0; padding-top: 0; color: #E2E8F0; }
.clearfix::after { content: ""; clear: both; display: table; }

/* Highlight definitions for smart tooltips */
.smart-term { 
    border-bottom: 2px dotted #3B82F6; 
    color: #93C5FD; 
    font-weight: 500; 
    cursor: help; 
    position: relative; 
}
.smart-term::after {
    content: attr(data-tooltip);
    position: absolute;
    bottom: 125%;
    left: 50%;
    transform: translateX(-50%);
    background-color: #1E293B;
    color: #F8FAFC;
    padding: 8px 12px;
    border-radius: 6px;
    border: 1px solid #475569;
    font-size: 0.85rem;
    font-family: 'Inter', sans-serif;
    white-space: pre-wrap;
    width: max-content;
    max-width: 300px;
    box-shadow: 0 10px 15px -3px rgba(0, 0, 0, 0.4);
    opacity: 0;
    visibility: hidden;
    transition: opacity 0.2s, visibility 0.2s;
    z-index: 100;
    pointer-events: none;
}
.smart-term:hover::after {
    opacity: 1;
    visibility: visible;
}
</style>
<div class="smart-doc clearfix">
"""
        
        # Super-basic weaving: break summary into paragraphs, drop 1 keyframe per paragraph block
        import base64
        import re
        paragraphs = [p for p in re.split(r'\r?\n\s*\r?\n', summary_text) if p.strip()]
        
        kf_idx = 0
        for idx, para in enumerate(paragraphs):
            kf_html = ""
            # If we have a keyframe for this chunk, encode it to base64 to inject into pure HTML
            if kf_idx < len(kf_meta) and kf_dir:
                kf = kf_meta[kf_idx]
                fname = kf.get("file_name", "")
                ts = kf.get("timestamp", "??:??")
                conf = kf.get("confidence_score", 0)
                img_path = os.path.join(kf_dir, fname)
                
                if os.path.exists(img_path):
                    with open(img_path, "rb") as image_file:
                        encoded_string = base64.b64encode(image_file.read()).decode()
                        img_src = f"data:image/jpeg;base64,{encoded_string}"
                        
                        kf_html = f"""
<div class="inline-kf">
    <a href="{img_src}" target="_blank" rel="noopener noreferrer">
        <img src="{img_src}" alt="Keyframe {ts}">
    </a>
    <div class="kf-caption">
        <span>{ts}</span>
    </div>
</div>
"""
                        kf_idx += 1
            
            import markdown
            import re
            
            # Prepare tooltip substitutions based on extracted formulas/definitions
            extracted_terms = data.get("formulas", [])
            for item in extracted_terms:
                term_name = item.get("name", "")
                term_def = item.get("definition", item.get("formula", ""))
                if term_name and term_def:
                    # Escape quotes in definition for HTML attribute
                    clean_def = term_def.replace('"', '&quot;').replace("'", "&#39;")
                    # Use a regex word boundary to only replace whole words, case-insensitive
                    pattern = re.compile(rf'\b({re.escape(term_name)})\b', re.IGNORECASE)
                    para = pattern.sub(rf'<span class="smart-term" data-tooltip="{clean_def}">\1</span>', para)

            # Convert markdown in the paragraph to HTML. It will wrap normal text in <p> tags and format headers like <h2>
            para_html = markdown.markdown(para)
            
            # Combine the floating keyframe div and the text paragraph
            html_doc += f"""
<div class="doc-paragraph clearfix">
{kf_html}
{para_html}
</div>
"""
            
        # Append any leftover keyframes at the end if there were more keyframes than paragraphs
        while kf_idx < len(kf_meta) and kf_dir:
            kf = kf_meta[kf_idx]
            fname = kf.get("file_name", "")
            ts = kf.get("timestamp", "??:??")
            conf = kf.get("confidence_score", 0)
            img_path = os.path.join(kf_dir, fname)
            
            if os.path.exists(img_path):
                with open(img_path, "rb") as image_file:
                    encoded_string = base64.b64encode(image_file.read()).decode()
                    img_src = f"data:image/jpeg;base64,{encoded_string}"
                    
                    html_doc += f"""
<div class="doc-paragraph">
    <div class="inline-kf">
        <a href="{img_src}" target="_blank" rel="noopener noreferrer">
            <img src="{img_src}" alt="Keyframe {ts}">
        </a>
        <div class="kf-caption">
            <span>{ts}</span>
        </div>
    </div>
</div>
"""
            kf_idx += 1
            
        html_doc += "</div>"
        
        # Render the knitted Smart Document
        st.markdown(html_doc, unsafe_allow_html=True)
        st.markdown("---")
            
        # Formulas
        if data.get("formulas"):
            st.markdown("### Key Formulas & Definitions")
            for item in data["formulas"]:
                item_type = item.get("type", "definition").upper()
                name = item.get("name", "")
                content = item.get("content", "")
                explanation = item.get("explanation", "")
                
                with st.expander(f"**[{item_type}]** {name}", expanded=False):
                    if content:
                        st.markdown(f"{content}")
                    if explanation:
                        st.caption(f"→ {explanation}")
                        
    # ─── 🗺️ Concept Dashboard (Footer) ───
    if data.get("cmap_data", {}).get("nodes"):
        st.markdown("---")
        st.markdown("## Concept Map Dashboard")
        st.caption("A high-level overview of the relationships discussed in this video.")
        
        cmap = data["cmap_data"]
        nodes = cmap.get("nodes", [])
        edges = cmap.get("edges", [])
        
        mermaid_lines = ["graph TD"]
        valid_node_ids = set()
        
        for node in nodes:
            nid = str(node.get("id", "")).strip()
            nid = "".join(c for c in nid if c.isalnum() or c == "_")
            if not nid:
                continue
            valid_node_ids.add(nid)
            lbl = str(node.get("label", ""))
            for ch in ['"', "'", '(', ')', '[', ']', '{', '}', '|', '>', '<', '&', '#', ';']:
                lbl = lbl.replace(ch, '')
            lbl = lbl.strip()
            if not lbl:
                lbl = "Unknown"
            mermaid_lines.append(f"    {nid}[{lbl}]")
            
        for edge in edges:
            from_id = str(edge.get("from", "")).strip()
            from_id = "".join(c for c in from_id if c.isalnum() or c == "_")
            to_id = str(edge.get("to", "")).strip()
            to_id = "".join(c for c in to_id if c.isalnum() or c == "_")
            
            if from_id not in valid_node_ids or to_id not in valid_node_ids:
                continue
            
            rel = str(edge.get("label", ""))
            for ch in ['"', "'", '(', ')', '[', ']', '{', '}', '|', '>', '<', '&', '#', ';']:
                rel = rel.replace(ch, '')
            rel = rel.strip()
            
            if rel:
                mermaid_lines.append(f"    {from_id} -->|{rel}| {to_id}")
            else:
                mermaid_lines.append(f"    {from_id} --> {to_id}")
        
        mermaid_code = "\n".join(mermaid_lines)
        
        if len(valid_node_ids) > 0 and mermaid_code != "graph TD":
            try:
                import streamlit_mermaid as stmd
                stmd.st_mermaid(mermaid_code)
            except Exception as e:
                st.warning(f"Mermaid render error: {e}")
                st.code(mermaid_code, language="mermaid")
        else:
            st.info("Concept map diagram could not be generated from AI output.")
            
            # Show nodes grouped by type
            main_nodes = [n for n in nodes if n.get("type") == "main"]
            sub_nodes = [n for n in nodes if n.get("type") == "sub"]
            detail_nodes = [n for n in nodes if n.get("type") == "detail"]
            
            col_a, col_b, col_c = st.columns(3)
            with col_a:
                if main_nodes:
                    st.markdown("**Main Concepts**")
                    for n in main_nodes:
                        st.markdown(f"- {n['label']}")
            with col_b:
                if sub_nodes:
                    st.markdown("**Sub Topics**")
                    for n in sub_nodes:
                        st.markdown(f"- {n['label']}")
            with col_c:
                if detail_nodes:
                    st.markdown("**Details**")
                    for n in detail_nodes:
                        st.markdown(f"- {n['label']}")
            
            st.markdown("#### Relationships")
            for edge in edges:
                from_l = next((n["label"] for n in nodes if n["id"] == edge["from"]), edge["from"])
                to_l = next((n["label"] for n in nodes if n["id"] == edge["to"]), edge["to"])
                rel = edge.get("label", "relates to")
                st.markdown(f"- **{from_l}** ─[{rel}]→ **{to_l}**")
