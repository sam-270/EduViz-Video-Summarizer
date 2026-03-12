"""
EduViz Evaluation Script
========================
Measures accuracy across all pipeline components:
  1. Transcription  → Word Error Rate (WER)
  2. Summary        → ROUGE-1, ROUGE-2, ROUGE-L
  3. Keyframes      → Precision, Recall, F1
  4. MCQs           → Auto-validation (answer exists, options valid)
  5. Formulas       → Extraction count & coverage
  6. Concept Map    → Node/edge completeness

Usage:
  python evaluate.py --video "lecture.mp4" --reference-transcript "transcript.txt"
  python evaluate.py --video "lecture.mp4"   (skips WER if no reference)
  python evaluate.py --cached-result "summaries/cache/yt_XXXX/result.json"
"""

import os
import sys
import json
import time
import argparse
import logging
from collections import OrderedDict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

logging.basicConfig(level=logging.INFO, format="%(message)s")
logger = logging.getLogger("evaluate")


# ═══════════════════════════════════════════════════
# 1. TRANSCRIPTION — Word Error Rate (WER)
# ═══════════════════════════════════════════════════
def compute_wer(reference: str, hypothesis: str) -> dict:
    """
    Compute Word Error Rate between reference and hypothesis transcripts.
    WER = (Substitutions + Insertions + Deletions) / Reference Length
    Uses dynamic programming (Levenshtein distance on words).
    """
    ref_words = reference.lower().split()
    hyp_words = hypothesis.lower().split()
    
    r_len = len(ref_words)
    h_len = len(hyp_words)
    
    # DP table
    d = [[0] * (h_len + 1) for _ in range(r_len + 1)]
    for i in range(r_len + 1):
        d[i][0] = i
    for j in range(h_len + 1):
        d[0][j] = j
    
    for i in range(1, r_len + 1):
        for j in range(1, h_len + 1):
            if ref_words[i - 1] == hyp_words[j - 1]:
                d[i][j] = d[i - 1][j - 1]
            else:
                sub = d[i - 1][j - 1] + 1
                ins = d[i][j - 1] + 1
                dlt = d[i - 1][j] + 1
                d[i][j] = min(sub, ins, dlt)
    
    errors = d[r_len][h_len]
    wer = errors / r_len if r_len > 0 else 0.0
    
    return {
        "wer": round(wer * 100, 2),  # as percentage
        "errors": errors,
        "ref_words": r_len,
        "hyp_words": h_len,
        "accuracy": round((1 - wer) * 100, 2),
    }


# ═══════════════════════════════════════════════════
# 2. SUMMARY — ROUGE Scores
# ═══════════════════════════════════════════════════
def compute_rouge(reference: str, hypothesis: str) -> dict:
    """
    Compute ROUGE-1, ROUGE-2, ROUGE-L scores.
    Pure Python implementation (no external dependencies).
    """
    def get_ngrams(text, n):
        words = text.lower().split()
        return [tuple(words[i:i+n]) for i in range(len(words) - n + 1)]
    
    def rouge_n(ref, hyp, n):
        ref_ngrams = get_ngrams(ref, n)
        hyp_ngrams = get_ngrams(hyp, n)
        
        if not ref_ngrams or not hyp_ngrams:
            return {"precision": 0, "recall": 0, "f1": 0}
        
        ref_counts = {}
        for ng in ref_ngrams:
            ref_counts[ng] = ref_counts.get(ng, 0) + 1
        
        hyp_counts = {}
        for ng in hyp_ngrams:
            hyp_counts[ng] = hyp_counts.get(ng, 0) + 1
        
        overlap = 0
        for ng, count in hyp_counts.items():
            overlap += min(count, ref_counts.get(ng, 0))
        
        precision = overlap / len(hyp_ngrams) if hyp_ngrams else 0
        recall = overlap / len(ref_ngrams) if ref_ngrams else 0
        f1 = 2 * precision * recall / (precision + recall) if (precision + recall) > 0 else 0
        
        return {
            "precision": round(precision, 4),
            "recall": round(recall, 4),
            "f1": round(f1, 4),
        }
    
    def lcs_length(x, y):
        m, n = len(x), len(y)
        table = [[0] * (n + 1) for _ in range(m + 1)]
        for i in range(1, m + 1):
            for j in range(1, n + 1):
                if x[i-1] == y[j-1]:
                    table[i][j] = table[i-1][j-1] + 1
                else:
                    table[i][j] = max(table[i-1][j], table[i][j-1])
        return table[m][n]
    
    def rouge_l(ref, hyp):
        ref_words = ref.lower().split()
        hyp_words = hyp.lower().split()
        
        if not ref_words or not hyp_words:
            return {"precision": 0, "recall": 0, "f1": 0}
        
        lcs = lcs_length(ref_words, hyp_words)
        precision = lcs / len(hyp_words) if hyp_words else 0
        recall = lcs / len(ref_words) if ref_words else 0
        f1 = 2 * precision * recall / (precision + recall) if (precision + recall) > 0 else 0
        
        return {
            "precision": round(precision, 4),
            "recall": round(recall, 4),
            "f1": round(f1, 4),
        }
    
    return {
        "rouge_1": rouge_n(reference, hypothesis, 1),
        "rouge_2": rouge_n(reference, hypothesis, 2),
        "rouge_l": rouge_l(reference, hypothesis),
    }


# ═══════════════════════════════════════════════════
# 3. KEYFRAMES — Quality Metrics
# ═══════════════════════════════════════════════════
def evaluate_keyframes(keyframe_metadata: list, video_duration_sec: float = None) -> dict:
    """
    Evaluate keyframe extraction quality using proxy metrics:
    - Temporal coverage: are keyframes spread across the video?
    - Diversity: unique timestamps (no duplicates)?
    - Confidence distribution
    """
    if not keyframe_metadata:
        return {"status": "no_keyframes", "count": 0}
    
    count = len(keyframe_metadata)
    
    # Parse timestamps to seconds
    timestamps_sec = []
    for kf in keyframe_metadata:
        ts = kf.get("timestamp", "00:00")
        parts = ts.split(":")
        if len(parts) == 2:
            sec = int(parts[0]) * 60 + int(parts[1])
        elif len(parts) == 3:
            sec = int(parts[0]) * 3600 + int(parts[1]) * 60 + int(parts[2])
        else:
            sec = 0
        timestamps_sec.append(sec)
    
    timestamps_sec.sort()
    
    # Temporal coverage
    if video_duration_sec and video_duration_sec > 0:
        first = timestamps_sec[0]
        last = timestamps_sec[-1]
        coverage = (last - first) / video_duration_sec
    else:
        coverage = None
    
    # Temporal gaps
    gaps = []
    for i in range(1, len(timestamps_sec)):
        gaps.append(timestamps_sec[i] - timestamps_sec[i-1])
    
    avg_gap = sum(gaps) / len(gaps) if gaps else 0
    max_gap = max(gaps) if gaps else 0
    
    # Confidence scores
    confidences = [kf.get("confidence_score", 0) for kf in keyframe_metadata]
    avg_conf = sum(confidences) / len(confidences) if confidences else 0
    
    # Unique check
    unique_timestamps = len(set(timestamps_sec))
    
    result = {
        "total_keyframes": count,
        "unique_timestamps": unique_timestamps,
        "duplicates": count - unique_timestamps,
        "avg_gap_seconds": round(avg_gap, 1),
        "max_gap_seconds": max_gap,
        "avg_confidence": round(avg_conf, 2),
        "min_confidence": round(min(confidences), 2) if confidences else 0,
        "max_confidence": round(max(confidences), 2) if confidences else 0,
    }
    
    if coverage is not None:
        result["temporal_coverage"] = f"{coverage*100:.1f}%"
    
    return result


# ═══════════════════════════════════════════════════
# 4. MCQs — Auto-Validation
# ═══════════════════════════════════════════════════
def evaluate_mcqs(mcqs: list) -> dict:
    """
    Auto-validate MCQ structure and quality:
    - Does each MCQ have a question, options, and answer?
    - Is the answer key valid (exists in options)?
    - Are there enough options per question?
    """
    if not mcqs:
        return {"status": "no_mcqs", "count": 0}
    
    total = len(mcqs)
    valid = 0
    issues = []
    
    for i, mcq in enumerate(mcqs):
        q = mcq.get("question", "")
        opts = mcq.get("options", {})
        ans = mcq.get("answer", "")
        exp = mcq.get("explanation", "")
        
        mcq_issues = []
        
        if not q:
            mcq_issues.append("missing question")
        if not opts or len(opts) < 2:
            mcq_issues.append(f"too few options ({len(opts)})")
        if ans and ans not in opts:
            mcq_issues.append(f"answer '{ans}' not in options")
        if not ans:
            mcq_issues.append("missing answer key")
        if not exp:
            mcq_issues.append("missing explanation")
        
        if not mcq_issues:
            valid += 1
        else:
            issues.append(f"Q{i+1}: {', '.join(mcq_issues)}")
    
    return {
        "total_mcqs": total,
        "valid_mcqs": valid,
        "validity_rate": f"{valid/total*100:.1f}%" if total > 0 else "N/A",
        "avg_options": round(sum(len(m.get("options", {})) for m in mcqs) / total, 1) if total > 0 else 0,
        "has_explanations": sum(1 for m in mcqs if m.get("explanation")) ,
        "issues": issues[:5],  # Show first 5 issues
    }


# ═══════════════════════════════════════════════════
# 5. FORMULAS — Extraction Quality
# ═══════════════════════════════════════════════════
def evaluate_formulas(formulas: list) -> dict:
    """Evaluate formula/definition extraction quality."""
    if not formulas:
        return {"status": "no_formulas", "count": 0}
    
    types = {}
    complete = 0
    
    for item in formulas:
        t = item.get("type", "unknown")
        types[t] = types.get(t, 0) + 1
        
        has_name = bool(item.get("name"))
        has_content = bool(item.get("content"))
        has_explanation = bool(item.get("explanation"))
        
        if has_name and has_content and has_explanation:
            complete += 1
    
    return {
        "total_extracted": len(formulas),
        "fully_complete": complete,
        "completeness_rate": f"{complete/len(formulas)*100:.1f}%",
        "types_breakdown": types,
    }


# ═══════════════════════════════════════════════════
# 6. CONCEPT MAP — Structure Quality
# ═══════════════════════════════════════════════════
def evaluate_concept_map(cmap_data: dict) -> dict:
    """Evaluate concept map structure and connectivity."""
    if not cmap_data:
        return {"status": "no_concept_map"}
    
    nodes = cmap_data.get("nodes", [])
    edges = cmap_data.get("edges", [])
    
    if not nodes:
        return {"status": "empty_concept_map", "nodes": 0, "edges": 0}
    
    node_ids = {n.get("id") for n in nodes}
    valid_edges = [e for e in edges 
                   if e.get("from") in node_ids and e.get("to") in node_ids]
    
    # Connectivity: ratio of edges to nodes
    connectivity = len(valid_edges) / len(nodes) if nodes else 0
    
    # Labeled edges
    labeled = sum(1 for e in valid_edges if e.get("label"))
    
    # Node types
    node_types = {}
    for n in nodes:
        t = n.get("type", "unknown")
        node_types[t] = node_types.get(t, 0) + 1
    
    return {
        "total_nodes": len(nodes),
        "total_edges": len(edges),
        "valid_edges": len(valid_edges),
        "orphan_edges": len(edges) - len(valid_edges),
        "connectivity_ratio": round(connectivity, 2),
        "labeled_edges": labeled,
        "node_types": node_types,
    }


# ═══════════════════════════════════════════════════
# MAIN ORCHESTRATOR
# ═══════════════════════════════════════════════════
def run_evaluation(result: dict, reference_transcript: str = None, reference_summary: str = None):
    """Run full evaluation suite on a processed result."""
    
    report = OrderedDict()
    report["timestamp"] = time.strftime("%Y-%m-%d %H:%M:%S")
    report["video_title"] = result.get("video_title", "Unknown")
    
    print("\n" + "=" * 60)
    print("  EduViz EVALUATION REPORT")
    print("=" * 60)
    print(f"  Video: {report['video_title']}")
    print(f"  Date:  {report['timestamp']}")
    print("=" * 60)
    
    # ── 1. Transcription WER ──
    transcript = result.get("transcript", "")
    if reference_transcript and transcript:
        print("\n📝 1. TRANSCRIPTION (Word Error Rate)")
        print("-" * 40)
        wer_result = compute_wer(reference_transcript, transcript)
        report["transcription"] = wer_result
        print(f"   WER:           {wer_result['wer']}%")
        print(f"   Accuracy:      {wer_result['accuracy']}%")
        print(f"   Ref words:     {wer_result['ref_words']}")
        print(f"   Hyp words:     {wer_result['hyp_words']}")
        print(f"   Total errors:  {wer_result['errors']}")
    else:
        print("\n📝 1. TRANSCRIPTION — Skipped (no reference transcript provided)")
        report["transcription"] = {"status": "skipped"}
    
    # ── 2. Summary ROUGE ──
    summary = result.get("summary", "")
    if reference_summary and summary:
        print("\n📖 2. SUMMARY (ROUGE Scores)")
        print("-" * 40)
        rouge = compute_rouge(reference_summary, summary)
        report["summary"] = rouge
        for metric, scores in rouge.items():
            print(f"   {metric.upper():10s}  P={scores['precision']:.4f}  R={scores['recall']:.4f}  F1={scores['f1']:.4f}")
    elif summary:
        word_count = len(summary.split())
        print(f"\n📖 2. SUMMARY — {word_count} words generated (no reference for ROUGE)")
        report["summary"] = {"status": "generated", "word_count": word_count}
    else:
        print("\n📖 2. SUMMARY — Not generated")
        report["summary"] = {"status": "not_generated"}
    
    # ── 3. Keyframes ──
    kf_meta = result.get("keyframe_metadata", [])
    print("\n🖼️  3. KEYFRAME EXTRACTION")
    print("-" * 40)
    kf_eval = evaluate_keyframes(kf_meta)
    report["keyframes"] = kf_eval
    if kf_eval.get("total_keyframes", 0) > 0:
        print(f"   Total frames:     {kf_eval['total_keyframes']}")
        print(f"   Unique:           {kf_eval['unique_timestamps']}")
        print(f"   Duplicates:       {kf_eval['duplicates']}")
        print(f"   Avg gap:          {kf_eval['avg_gap_seconds']}s")
        print(f"   Max gap:          {kf_eval['max_gap_seconds']}s")
        print(f"   Confidence:       {kf_eval['avg_confidence']} avg  [{kf_eval['min_confidence']} - {kf_eval['max_confidence']}]")
        if "temporal_coverage" in kf_eval:
            print(f"   Coverage:         {kf_eval['temporal_coverage']}")
    else:
        print("   No keyframes extracted.")
    
    # ── 4. MCQs ──
    mcqs = result.get("mcqs", [])
    print("\n🃏 4. MCQ QUALITY")
    print("-" * 40)
    mcq_eval = evaluate_mcqs(mcqs)
    report["mcqs"] = mcq_eval
    if mcq_eval.get("total_mcqs", 0) > 0:
        print(f"   Total MCQs:       {mcq_eval['total_mcqs']}")
        print(f"   Valid:            {mcq_eval['valid_mcqs']}")
        print(f"   Validity rate:    {mcq_eval['validity_rate']}")
        print(f"   Avg options:      {mcq_eval['avg_options']}")
        print(f"   Has explanation:  {mcq_eval['has_explanations']}/{mcq_eval['total_mcqs']}")
        if mcq_eval["issues"]:
            print(f"   Issues:")
            for issue in mcq_eval["issues"]:
                print(f"     ⚠ {issue}")
    else:
        print("   No MCQs generated.")
    
    # ── 5. Formulas ──
    formulas = result.get("formulas", [])
    print("\n📐 5. FORMULA EXTRACTION")
    print("-" * 40)
    formula_eval = evaluate_formulas(formulas)
    report["formulas"] = formula_eval
    if formula_eval.get("total_extracted", 0) > 0:
        print(f"   Total extracted:  {formula_eval['total_extracted']}")
        print(f"   Fully complete:   {formula_eval['fully_complete']}")
        print(f"   Completeness:     {formula_eval['completeness_rate']}")
        print(f"   Types:            {formula_eval['types_breakdown']}")
    else:
        print("   No formulas extracted.")
    
    # ── 6. Concept Map ──
    cmap = result.get("cmap_data", {})
    print("\n🗺️  6. CONCEPT MAP")
    print("-" * 40)
    cmap_eval = evaluate_concept_map(cmap)
    report["concept_map"] = cmap_eval
    if cmap_eval.get("total_nodes", 0) > 0:
        print(f"   Nodes:            {cmap_eval['total_nodes']}")
        print(f"   Edges:            {cmap_eval['total_edges']} ({cmap_eval['valid_edges']} valid)")
        print(f"   Orphan edges:     {cmap_eval['orphan_edges']}")
        print(f"   Connectivity:     {cmap_eval['connectivity_ratio']} edges/node")
        print(f"   Labeled edges:    {cmap_eval['labeled_edges']}")
        print(f"   Node types:       {cmap_eval['node_types']}")
    else:
        print("   No concept map generated.")
    
    # ── Final Summary ──
    print("\n" + "=" * 60)
    print("  OVERALL SUMMARY")
    print("=" * 60)
    
    components = []
    if report.get("transcription", {}).get("accuracy"):
        components.append(f"  Transcription:   {report['transcription']['accuracy']}% accuracy")
    if report.get("summary", {}).get("rouge_l"):
        components.append(f"  Summary ROUGE-L: {report['summary']['rouge_l']['f1']}")
    if kf_eval.get("total_keyframes", 0) > 0:
        components.append(f"  Keyframes:       {kf_eval['total_keyframes']} frames, {kf_eval['avg_confidence']} avg confidence")
    if mcq_eval.get("total_mcqs", 0) > 0:
        components.append(f"  MCQs:            {mcq_eval['validity_rate']} valid ({mcq_eval['valid_mcqs']}/{mcq_eval['total_mcqs']})")
    if formula_eval.get("total_extracted", 0) > 0:
        components.append(f"  Formulas:        {formula_eval['completeness_rate']} complete ({formula_eval['fully_complete']}/{formula_eval['total_extracted']})")
    if cmap_eval.get("total_nodes", 0) > 0:
        components.append(f"  Concept Map:     {cmap_eval['total_nodes']} nodes, {cmap_eval['connectivity_ratio']} connectivity")
    
    for c in components:
        print(c)
    
    print("=" * 60)
    
    # Save report to JSON
    report_path = "evaluation_report.json"
    with open(report_path, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)
    print(f"\n💾 Full report saved to: {report_path}")
    
    return report


def main():
    parser = argparse.ArgumentParser(description="EduViz Evaluation Script")
    parser.add_argument("--video", type=str, help="Video path or YouTube URL to process and evaluate")
    parser.add_argument("--cached-result", type=str, help="Path to a cached result.json to evaluate directly")
    parser.add_argument("--reference-transcript", type=str, help="Path to ground-truth transcript (.txt)")
    parser.add_argument("--reference-summary", type=str, help="Path to ground-truth summary (.txt)")
    args = parser.parse_args()
    
    result = None
    
    # Option 1: Load from cached result
    if args.cached_result:
        print(f"Loading cached result from: {args.cached_result}")
        with open(args.cached_result, "r", encoding="utf-8") as f:
            result = json.load(f)
    
    # Option 2: Process video first, then evaluate
    elif args.video:
        print(f"Processing video: {args.video}")
        from app.main import process_video
        result = process_video(
            video_path=args.video,
            generate_timestamps=True,
            generate_mcqs=True,
            extract_formulas=True,
            generate_concept_map=True,
            extract_keyframes=True,
        )
    
    else:
        # Try to load the most recent cached result
        cache_dir = os.path.join("summaries", "cache")
        if os.path.isdir(cache_dir):
            entries = sorted(os.listdir(cache_dir), key=lambda d: os.path.getmtime(os.path.join(cache_dir, d)), reverse=True)
            for entry in entries:
                meta = os.path.join(cache_dir, entry, "result.json")
                if os.path.exists(meta):
                    print(f"Auto-loading most recent cached result: {entry}")
                    with open(meta, "r", encoding="utf-8") as f:
                        result = json.load(f)
                    break
        
        if result is None:
            print("No video or cached result specified.")
            print("Usage:")
            print("  python evaluate.py --video lecture.mp4")
            print("  python evaluate.py --cached-result summaries/cache/yt_XXX/result.json")
            return
    
    # Load references if provided
    ref_transcript = None
    ref_summary = None
    
    if args.reference_transcript and os.path.exists(args.reference_transcript):
        with open(args.reference_transcript, "r", encoding="utf-8") as f:
            ref_transcript = f.read().strip()
        print(f"Loaded reference transcript: {len(ref_transcript.split())} words")
    
    if args.reference_summary and os.path.exists(args.reference_summary):
        with open(args.reference_summary, "r", encoding="utf-8") as f:
            ref_summary = f.read().strip()
        print(f"Loaded reference summary: {len(ref_summary.split())} words")
    
    # Run evaluation
    run_evaluation(result, ref_transcript, ref_summary)


if __name__ == "__main__":
    main()
