import os
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.enum.text import PP_ALIGN
from pptx.dml.color import RGBColor

def apply_text_style(run, size=18, bold=False, rgb=(0,0,0)):
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.color.rgb = RGBColor(*rgb)

def create_presentation():
    prs = Presentation()
    
    # 1. Title Slide
    slide = prs.slides.add_slide(prs.slide_layouts[0])
    title = slide.shapes.title
    subtitle = slide.placeholders[1]
    
    title.text = "EduViz"
    run = title.text_frame.paragraphs[0].runs[0]
    apply_text_style(run, 44, True, (0, 51, 102))  # Dark Blue
    
    subtitle.text = "Intelligent Educational Video Summarization and Keyframe Extraction\nPresenters: [Your Name]\nDate: [Date]"
    
    # 2. Outline / Agenda
    slide = prs.slides.add_slide(prs.slide_layouts[1])
    title = slide.shapes.title
    body = slide.shapes.placeholders[1]
    title.text = "Outline"
    
    tf = body.text_frame
    tf.text = "1. Introduction & Motivation"
    for item in ["2. Literature Survey", "3. Proposed Pipeline", "4. Implementation & Architecture", 
                 "5. Results & Comparative Analysis", "6. System Constraints", "7. Conclusion", "8. References"]:
        p = tf.add_paragraph()
        p.text = item
        p.level = 0
        
    # 3. Introduction
    slide = prs.slides.add_slide(prs.slide_layouts[1])
    title = slide.shapes.title
    body = slide.shapes.placeholders[1]
    title.text = "Introduction & Motivation"
    tf = body.text_frame
    
    tf.text = "The Problem: Educational videos are often long and difficult to navigate for revision."
    p2 = tf.add_paragraph()
    p2.text = "The Need: A system that extracts high-value content such as formulas and diagrams."
    p3 = tf.add_paragraph()
    p3.text = "The Solution (EduViz): An automated pipeline intelligently summarizing and extracting key visuals."
    
    # 4. Literature Survey
    slide = prs.slides.add_slide(prs.slide_layouts[1])
    title = slide.shapes.title
    body = slide.shapes.placeholders[1]
    title.text = "Literature Survey"
    tf = body.text_frame
    tf.text = "Paper 1: Traditional keyframe extraction\n- Limitation: Misses context"
    p = tf.add_paragraph()
    p.text = "Paper 2: Deep-learning video summarization\n- Limitation: Too slow for real-time educational videos"
    p2 = tf.add_paragraph()
    p2.text = "System Positioning: EduViz provides high accuracy with real-time contextual awareness"

    # 5. Proposed System Pipeline
    slide = prs.slides.add_slide(prs.slide_layouts[1])
    title = slide.shapes.title
    body = slide.shapes.placeholders[1]
    title.text = "Proposed System Pipeline"
    tf = body.text_frame
    tf.text = "Phase 1: Video Input & Processing"
    p = tf.add_paragraph()
    p.text = "Phase 2: Adaptive Dual-Pass Keyframe Extraction"
    p = tf.add_paragraph()
    p.text = "Phase 3: OCR and Formula Extraction"
    p = tf.add_paragraph()
    p.text = "Phase 4: Summary Generation"
    p = tf.add_paragraph()
    p.text = "Progress: [● ○ ○ ○] (Step visual tracking)"

    # 6. Architecture / Implementation
    slide = prs.slides.add_slide(prs.slide_layouts[1])
    title = slide.shapes.title
    body = slide.shapes.placeholders[1]
    title.text = "Architecture / Implementation Details"
    tf = body.text_frame
    tf.text = "Core Modules:"
    p = tf.add_paragraph()
    p.text = "- adaptive_dual_pass.py: Handles the intelligent extraction"
    p.level = 1
    p2 = tf.add_paragraph()
    p2.text = "- Formula Extraction: Isolates and parses mathematical information"
    p2.level = 1
    p3 = tf.add_paragraph()
    p3.text = "- Streamlit Dashboard: For interactive navigation"
    p3.level = 1

    # 7. Results
    slide = prs.slides.add_slide(prs.slide_layouts[1])
    title = slide.shapes.title
    body = slide.shapes.placeholders[1]
    title.text = "Results & Performance"
    tf = body.text_frame
    tf.text = "System Evaluation vs Baseline:"
    
    p = tf.add_paragraph()
    p.text = "98.85% Micro F1-Score"
    p.level = 0
    p.font.size = Pt(40)
    p.font.bold = True
    p.font.color.rgb = RGBColor(0, 102, 204)
    p.alignment = PP_ALIGN.CENTER
    
    p2 = tf.add_paragraph()
    p2.text = "Highest accuracy among tested systems for educational content extraction."
    p2.level = 0

    # 8. Interactive Dashboard
    slide = prs.slides.add_slide(prs.slide_layouts[1])
    title = slide.shapes.title
    body = slide.shapes.placeholders[1]
    title.text = "Interactive Dashboard"
    tf = body.text_frame
    tf.text = "Streamlit UI Capabilities:"
    p = tf.add_paragraph()
    p.text = "- Hybrid navigation between video timeline and content"
    p = tf.add_paragraph()
    p.text = "- Seamless review of mathematical formulas alongside the presentation"
    p = tf.add_paragraph()
    p.text = "[Insert Screenshot or GIF of Dashboard Here]"
    p.font.italic = True
    
    # 9. Constraints
    slide = prs.slides.add_slide(prs.slide_layouts[1])
    title = slide.shapes.title
    body = slide.shapes.placeholders[1]
    title.text = "System Constraints"
    tf = body.text_frame
    tf.text = "1. Hardware overhead for high-resolution processing."
    p = tf.add_paragraph()
    p.text = "2. Edge cases involving heavily overlapping elements in Picture-in-Picture."

    # 10. Conclusion
    slide = prs.slides.add_slide(prs.slide_layouts[1])
    title = slide.shapes.title
    body = slide.shapes.placeholders[1]
    title.text = "Conclusion & Future Work"
    tf = body.text_frame
    tf.text = "Conclusion: Developed a highly accurate context-aware summarizer."
    p = tf.add_paragraph()
    p.text = "Future Integrations: Multi-lingual OCR support, Direct LMS plugins."

    # 11. References
    slide = prs.slides.add_slide(prs.slide_layouts[1])
    title = slide.shapes.title
    body = slide.shapes.placeholders[1]
    title.text = "References"
    tf = body.text_frame
    tf.text = "1. [Author A., Year], 'Title of Contextual Video Model', Conference XY"
    p = tf.add_paragraph()
    p.text = "2. [Author B., Year], 'Title of OCR for equations', Journal Z"

    # 12. Thank you
    slide = prs.slides.add_slide(prs.slide_layouts[0])
    title = slide.shapes.title
    subtitle = slide.placeholders[1]
    title.text = "Thank You!"
    subtitle.text = "Questions?\nEmail / Contact info"

    output_path = os.path.join(os.path.dirname(__file__), "EduViz_Improved_Presentation.pptx")
    prs.save(output_path)
    print("Presentation saved to:", output_path)

if __name__ == "__main__":
    create_presentation()
