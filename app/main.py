"""
EduSummarize — Educational Video Summarizer
CLI entry point for the summarization pipeline.

Usage:
    python -m app.main --video "lecture.mp4"
    python -m app.main --video "https://www.youtube.com/watch?v=xxx"
    python -m app.main --video "lecture.mp4" --output "my_summary.txt"
    python -m app.main --video "lecture.mp4" --mcqs --formulas
"""
import os
import sys
import time
import argparse
import logging
import concurrent.futures

from app import config
from app.services import utils, transcriber, cleaner, summarizer, mcq_generator, formula_extractor, youtube, concept_map, exporter
from app.services import keyframe_extractor


def setup_logging():
    """Configure logging with clean format."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)-5s | %(message)s",
        datefmt="%H:%M:%S"
    )
    return logging.getLogger(__name__)


def parse_args():
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(
        description="EduSummarize — Summarize educational videos using AI",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python -m app.main --video "lecture.mp4"
  python -m app.main --video "lecture.mp4" --output "notes.txt"
  python -m app.main --video "lecture.mp4" --words 300
  python -m app.main --video "lecture.mp4" --no-timestamps
        """
    )
    
    parser.add_argument(
        "--video", "-v",
        required=True,
        help="Path to the video file"
    )
    parser.add_argument(
        "--output", "-o",
        default=None,
        help="Output file path (default: summaries/<video_name>_summary.txt)"
    )
    parser.add_argument(
        "--words", "-w",
        type=int,
        default=config.TARGET_SUMMARY_WORDS,
        help=f"Target summary length in words (default: {config.TARGET_SUMMARY_WORDS})"
    )
    parser.add_argument(
        "--whisper-model",
        default=config.WHISPER_MODEL,
        choices=["tiny", "base", "small", "medium", "large"],
        help=f"Whisper model size (default: {config.WHISPER_MODEL})"
    )
    parser.add_argument(
        "--no-timestamps",
        action="store_true",
        help="Skip key timestamp generation"
    )
    parser.add_argument(
        "--mcqs",
        action="store_true",
        help="Generate multiple-choice questions from the lecture"
    )
    parser.add_argument(
        "--mcq-count",
        type=int,
        default=10,
        help="Number of MCQs to generate (default: 10)"
    )
    parser.add_argument(
        "--formulas",
        action="store_true",
        help="Extract key formulas, definitions, and rules from the lecture"
    )
    parser.add_argument(
        "--concept-map",
        action="store_true",
        help="Generate a concept map showing topic relationships"
    )
    parser.add_argument(
        "--pdf",
        action="store_true",
        help="Export output as a formatted PDF file"
    )
    parser.add_argument(
        "--docx",
        action="store_true",
        help="Export output as a formatted DOCX file"
    )
    parser.add_argument(
        "--all",
        action="store_true",
        help="Enable all features: timestamps, MCQs, formulas, concept map, keyframes"
    )
    parser.add_argument(
        "--keyframes",
        action="store_true",
        help="Extract key visual frames from the video"
    )
    parser.add_argument(
        "--max-keyframes",
        type=int,
        default=10,
        help="Maximum number of keyframes to extract (default: 10)"
    )
    
    return parser.parse_args()


def process_video(
    video_path: str,
    output_path: str = None,
    target_words: int = 250,
    whisper_model: str = "small",
    generate_timestamps: bool = True,
    generate_mcqs: bool = False,
    mcq_count: int = 10,
    extract_formulas: bool = False,
    generate_concept_map: bool = False,
    export_pdf: bool = False,
    export_docx: bool = False,
    extract_keyframes: bool = False,
    max_keyframes: int = 10,
    video_type: str = None,
    skip_outro: int = 25,
    progress_callback = None
):
    """
    Main processing pipeline: Video → Transcript → Summary + Key Moments.
    
    Smart pipeline: only runs API-dependent steps when text features are needed.
    Keyframe extraction runs 100% locally (zero API calls).
    """
    logger = logging.getLogger(__name__)
    
    # Helper for progress reporting
    def _notify(msg):
        logger.info(msg)
        if progress_callback:
            progress_callback(msg)
    
    # Validate input
    is_yt = youtube.is_youtube_url(video_path)
    if not is_yt and not os.path.exists(video_path):
        raise FileNotFoundError(f"Video not found: {video_path}")
        
    video_title = "YouTube Video" if is_yt else os.path.basename(video_path)
    
    # Setup output path
    if output_path is None:
        utils.ensure_dir(config.OUTPUT_DIR)
        output_path = utils.get_output_path(video_path, config.OUTPUT_DIR)
    else:
        utils.ensure_dir(os.path.dirname(output_path) or ".")
    
    # Clean ALL previous outputs and temporary files across directories
    utils.cleanup_old_media(video_path if not is_yt else None)
    
    audio_path = config.TEMP_AUDIO
    youtube_audio = None
    
    # Determine if any text-based (API) features are requested
    # If generate_timestamps is True, we need the text pipeline to generate the summary.
    keyframes_only = (extract_keyframes and not generate_timestamps and not generate_mcqs and
                      not extract_formulas and not generate_concept_map)
    needs_transcript = not keyframes_only
    
    try:
        # Initialize text-based variables
        summary = ""
        moments = []
        moments_text = ""
        mcqs = []
        mcqs_text = ""
        formulas = []
        formulas_text = ""
        cmap_data = {}
        concept_map_text = ""
        
        # ── RESOLVE MEDIA SOURCES ──
        is_yt = youtube.is_youtube_url(video_path)
        if is_yt:
            if extract_keyframes:
                _notify("• Downloading video")
                yt_result = youtube.download_video(video_path, "temp_yt_video")
                video_path = yt_result["path"]
                youtube_audio = video_path  # Tracked for cleanup
                if needs_transcript:
                    _notify("• Extracting audio")
                    utils.extract_audio(video_path, audio_path)
            else:
                if needs_transcript:
                    _notify("• Downloading audio")
                    yt_result = youtube.download_audio(video_path, "temp_yt_audio")
                    audio_path = yt_result["path"]
                    youtube_audio = audio_path
            
            # If yt_result was populated, update title
            if 'yt_result' in locals():
                video_title = yt_result.get("title", video_title)
                logger.info(f"Processed YouTube video: {video_title}")
        else:
            if needs_transcript:
                _notify("• Extracting audio")
                utils.extract_audio(video_path, audio_path)
        
        # ── START LOCAL PIPELINE IN BACKGROUND ──
        keyframe_future = None
        executor = None
        if extract_keyframes:
            _notify("• Processing keyframes")
            summary_dir = os.path.dirname(output_path) or "summaries"
            keyframes_dir = os.path.join(summary_dir, "keyframes")
            
            executor = concurrent.futures.ThreadPoolExecutor(max_workers=1)
            keyframe_future = executor.submit(
                keyframe_extractor.extract_keyframes,
                video_path=video_path,
                output_dir=keyframes_dir,
                max_frames=max_keyframes,
                video_type=video_type,
                skip_outro=skip_outro
            )
        
        # ── TEXT-BASED PIPELINE (requires API calls) ──
        if needs_transcript:
            # Step 2: Transcribe
            _notify("• Transcribing")
            result = transcriber.transcribe(audio_path, config.GROQ_API_KEY, whisper_model)
            
            # Step 3: Clean transcript
            clean_text = cleaner.clean_transcript(result["text"])
            clean_text = cleaner.remove_repetitions(clean_text)
            
            # Step 4: Generate summary + timestamps
            _notify("• Generating summary")
            summarizer.initialize(config.GROQ_API_KEY, config.GROQ_MODEL)
            output_data = summarizer.summarize_with_timestamps(
                transcript=clean_text,
                segments=result["segments"] if generate_timestamps else None,
                target_words=target_words,
                key_moments_count=config.KEY_MOMENTS_COUNT,
                max_retries=config.MAX_RETRIES,
                retry_wait=config.RETRY_WAIT_BASE,
                generate_timestamps=generate_timestamps
            )
            
            summary = output_data["summary"]
            moments = output_data["moments"]
            moments_text = summarizer.format_moments_text(moments)
            
            # Pause before switching to fast model
            if generate_mcqs or extract_formulas or generate_concept_map:
                time.sleep(1)
            
            # Step 5: MCQs
            if generate_mcqs:
                _notify("• Creating MCQs")
                mcq_generator.initialize(config.GROQ_API_KEY, config.GROQ_FAST_MODEL)
                mcqs = mcq_generator.generate_mcqs(
                    clean_text,
                    count=mcq_count,
                    max_retries=config.MAX_RETRIES,
                    retry_wait=config.RETRY_WAIT_BASE
                )
                mcqs_text = mcq_generator.format_mcqs_text(mcqs)
                if extract_formulas or generate_concept_map:
                    time.sleep(1)
            
            # Step 6: Formulas
            if extract_formulas:
                _notify("• Extracting formulas")
                formula_extractor.initialize(config.GROQ_API_KEY, config.GROQ_FAST_MODEL)
                formulas = formula_extractor.extract_formulas(
                    clean_text,
                    max_retries=config.MAX_RETRIES,
                    retry_wait=config.RETRY_WAIT_BASE
                )
                formulas_text = formula_extractor.format_formulas_text(formulas)
                if generate_concept_map:
                    time.sleep(1)
            
            # Step 7: Concept Map
            if generate_concept_map:
                _notify("• Building concept map")
                concept_map.initialize(config.GROQ_API_KEY, config.GROQ_FAST_MODEL)
                cmap_data = concept_map.generate_concept_map(
                    clean_text,
                    max_retries=config.MAX_RETRIES,
                    retry_wait=config.RETRY_WAIT_BASE
                )
                concept_map_text = concept_map.format_concept_map_text(cmap_data)
        
        # ── COLLECT LOCAL PIPELINE RESULTS ──
        
        keyframes_text = ""
        keyframe_metadata = []
        if extract_keyframes and keyframe_future is not None:
            if not keyframe_future.done():
                pass
            
            keyframe_metadata = keyframe_future.result()
            keyframes_text = keyframe_extractor.format_keyframes_text(keyframe_metadata)
            if executor:
                executor.shutdown(wait=False)
        
        # Save output
        with open(output_path, "w", encoding="utf-8") as f:
            if summary:
                f.write(summary)
            if moments_text:
                f.write("\n\n" + moments_text)
            if formulas_text:
                f.write("\n\n" + formulas_text)
            if concept_map_text:
                f.write("\n\n" + concept_map_text)
            if mcqs_text:
                f.write("\n\n" + mcqs_text)
            if keyframes_text:
                f.write(("\n\n" if summary else "") + keyframes_text)
        
        logger.info("=" * 50)
        logger.info(f"✅ DONE! Output saved to: {output_path}")
        if summary:
            logger.info(f"   Summary: {len(summary.split())} words")
        if moments:
            logger.info(f"   Key Moments: {len(moments)} timestamps")
        if generate_mcqs:
            logger.info(f"   MCQs: {len(mcqs) if mcqs_text else 0} questions")
        if extract_formulas:
            logger.info(f"   Formulas: {len(formulas) if formulas_text else 0} items")
        if generate_concept_map:
            logger.info(f"   Concept Map: {len(cmap_data.get('nodes', []))} nodes")
        if extract_keyframes:
            logger.info(f"   Keyframes: {len(keyframe_metadata)} frames")
        logger.info("=" * 50)
        
        # Export to PDF/DOCX if requested
        video_title = os.path.splitext(os.path.basename(video_path))[0].replace("_", " ")
        full_content = open(output_path, "r", encoding="utf-8").read()
        
        if export_pdf:
            pdf_path = output_path.replace(".txt", ".pdf")
            kf_dir = os.path.join(summary_dir, "keyframes") if extract_keyframes else None
            exporter.export_pdf(
                output_path=pdf_path,
                title=video_title,
                summary=summary,
                moments=moments,
                formulas=formulas,
                cmap_data=cmap_data,
                mcqs=mcqs,
                keyframes_dir=kf_dir,
                keyframe_metadata=keyframe_metadata,
            )
            logger.info(f"   PDF: {pdf_path}")
        
        if export_docx:
            docx_path = output_path.replace(".txt", ".docx")
            exporter.export_docx(full_content, docx_path, title=video_title)
            logger.info(f"   DOCX: {docx_path}")
        
        # Return structured result for UI consumption
        result = {
            "output_path": output_path,
            "transcript": clean_text if needs_transcript else "",
            "summary": summary,
            "moments": moments,
            "formulas": formulas,
            "mcqs": mcqs,
            "cmap_data": cmap_data,
            "keyframe_metadata": keyframe_metadata,
            "keyframes_dir": os.path.join(summary_dir, "keyframes") if extract_keyframes else None,
            "video_title": video_title,
        }
        return result
        
    finally:
        # Always clean up temp files
        utils.cleanup_temp_files(config.TEMP_AUDIO)
        if youtube_audio and os.path.exists(youtube_audio):
            utils.cleanup_temp_files(youtube_audio)


def main():
    """CLI entry point."""
    logger = setup_logging()
    
    try:
        args = parse_args()
        
        logger.info("=" * 50)
        logger.info("🎓 EduSummarize — Educational Video Summarizer")
        logger.info("=" * 50)
        logger.info(f"Video:      {args.video}")
        logger.info(f"Model:      {config.GROQ_MODEL}")
        logger.info(f"Whisper:    {args.whisper_model}")
        logger.info(f"Target:     {args.words} words")
        logger.info(f"Timestamps: {'OFF' if args.no_timestamps else 'ON'}")
        # Handle --all flag early so log shows correct state
        mcqs = args.mcqs or args.all
        formulas = args.formulas or args.all
        cmap = args.concept_map or args.all
        kf = args.keyframes or args.all
        logger.info(f"MCQs:       {'ON' if mcqs else 'OFF'}")
        logger.info(f"Formulas:   {'ON' if formulas else 'OFF'}")
        logger.info(f"ConceptMap: {'ON' if cmap else 'OFF'}")
        logger.info(f"Keyframes:  {'ON' if kf else 'OFF'}")
        logger.info(f"PDF:        {'ON' if args.pdf else 'OFF'}")
        logger.info(f"DOCX:       {'ON' if args.docx else 'OFF'}")
        logger.info("=" * 50)
        
        output = process_video(
            video_path=args.video,
            output_path=args.output,
            target_words=args.words,
            whisper_model=args.whisper_model,
            generate_timestamps=not args.no_timestamps,
            generate_mcqs=mcqs,
            mcq_count=args.mcq_count,
            extract_formulas=formulas,
            generate_concept_map=cmap,
            export_pdf=args.pdf,
            export_docx=args.docx,
            extract_keyframes=kf,
            max_keyframes=args.max_keyframes
        )
        
        # Print output to console (handle Unicode on Windows)
        output_file = output["output_path"] if isinstance(output, dict) else output
        with open(output_file, "r", encoding="utf-8") as f:
            content = f.read()
            try:
                print("\n" + content)
            except UnicodeEncodeError:
                print("\n" + content.encode("ascii", errors="replace").decode("ascii"))
        
        return 0
        
    except KeyboardInterrupt:
        logger.warning("Interrupted by user")
        return 1
    except Exception as e:
        logger.error(f"Error: {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
