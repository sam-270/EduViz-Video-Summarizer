"""
PDF & DOCX Exporter for EduSummarize.
Uses STRUCTURED DATA (dicts/lists) directly — no text parsing needed.

PDF Layout:
  Page 1+:  Title + Summary + Key Timestamps + Formulas/Definitions
  New page: Keyframes (3 embedded images per page)
  New page: Concept Map
  New page: MCQ Section
"""
import os
import re
import json
import logging

logger = logging.getLogger(__name__)


def _sanitize(text: str) -> str:
    """Remove ALL non-ASCII characters for PDF compatibility."""
    replacements = {
        '→': '->', '─': '-', '▶': '>', '►': '>',
        '•': '-', '✅': '', '💡': '', '📌': '', '📝': '',
        '📐': '', '🗺️': '', '🗺': '', '📖': '', '🎯': '',
        '🖼️': '', '🖼': '', '🎓': '',
    }
    for old, new in replacements.items():
        text = text.replace(old, new)
    return text.encode('ascii', 'ignore').decode('ascii').strip()


def export_pdf(output_path: str, title: str = "Lecture Notes",
               summary: str = "", moments: list = None,
               formulas: list = None, cmap_data: dict = None,
               mcqs: list = None, keyframes_dir: str = None,
               keyframe_metadata: list = None, pdf_mode: str = "concise"):
    """
    Export structured data directly to PDF.
    Now utilizes a robust HTML-to-PDF engine (xhtml2pdf), resolving content truncation issues.
    """
    import markdown
    from xhtml2pdf import pisa
    
    moments = moments or []
    formulas = formulas or []
    mcqs = mcqs or []
    cmap_data = cmap_data or {}
    keyframe_metadata = keyframe_metadata or []
    
    is_concise = (pdf_mode.lower() == "concise")
    if is_concise:
        # Constrain arrays for concise Executive Summary
        keyframe_metadata = keyframe_metadata[:4]
    
    css_margin = "1cm" if is_concise else "2cm"
    css_bottom = "0.5cm" if is_concise else "1cm"
    
    html = [
        "<!DOCTYPE html>",
        "<html>",
        "<head>",
        "<meta charset='utf-8'>",
        "<style>",
        f"""
        @page {{
            size: letter portrait;
            margin: {css_margin};
            @frame footer {{
                -pdf-frame-content: footerContent;
                bottom: {css_bottom}; margin-left: {css_margin}; margin-right: {css_margin}; height: 1cm;
            }}
        }}
        body {{ font-family: {'Helvetica, Arial, sans-serif' if is_concise else 'Georgia, "Times New Roman", serif'}; color: {'#212121' if is_concise else '#333333'}; line-height: {'1.3' if is_concise else '1.7'}; font-size: {'9.5pt' if is_concise else '11pt'}; }}
        h1 {{ color: {'#212121' if is_concise else '#1a237e'}; border-bottom: 2px solid {'#2962FF' if is_concise else '#3f51b5'}; padding-bottom: 3px; font-size: {'18pt' if is_concise else '22pt'}; margin-bottom: 15px; font-family: {'Helvetica, Arial, sans-serif' if is_concise else 'Georgia, serif'}; }}
        h2 {{ color: {'#2962FF' if is_concise else '#283593'}; font-size: {'14pt' if is_concise else '16pt'}; margin-top: {'15px' if is_concise else '25px'}; border-bottom: 1px solid {'#2962FF' if is_concise else '#c5cae9'}; padding-bottom: 5px; margin-bottom: 15px; font-family: {'Helvetica, Arial, sans-serif' if is_concise else 'Georgia, serif'}; }}
        h3 {{ color: #555555; font-size: {'11pt' if is_concise else '13pt'}; margin-top: 15px; }}
        .timestamp {{ color: {'#00783C' if is_concise else '#2e7d32'}; font-weight: bold; background-color: {'transparent' if is_concise else '#e8f5e9'}; padding: {'0' if is_concise else '3px 8px'}; border-radius: 4px; font-family: {'inherit' if is_concise else 'Courier, monospace'}; font-size: {'inherit' if is_concise else '10pt'}; border: {'none' if is_concise else '1px solid #c8e6c9'}; }}
        .formula-box {{ background-color: {'#f9f9f9' if is_concise else '#f8f9fa'}; padding: {'8px' if is_concise else '15px'}; border-left: {'3px solid #8C3C00' if is_concise else '5px solid #f57c00'}; margin-bottom: {'8px' if is_concise else '20px'}; border-radius: {'0' if is_concise else '4px'}; }}
        .formula-title {{ color: {'#8C3C00' if is_concise else '#e65100'}; font-weight: bold; font-size: {'10.5pt' if is_concise else '12pt'}; margin-bottom: 3px; }}
        .mcq-box {{ border: {'none' if is_concise else '1px solid #e0e0e0'}; background-color: {'transparent' if is_concise else '#ffffff'}; padding: {'5px 0' if is_concise else '20px'}; margin-bottom: {'10px' if is_concise else '25px'}; border-radius: {'0' if is_concise else '8px'}; border-bottom: {'1px solid #eee' if is_concise else '1px solid #e0e0e0'}; }}
        .mcq-q {{ font-weight: bold; margin-bottom: 5px; font-size: {'10pt' if is_concise else '11.5pt'}; color: {'inherit' if is_concise else '#1a237e'}; }}
        .mcq-ans {{ color: {'#00783C' if is_concise else '#2e7d32'}; font-weight: bold; margin-top: 5px; border-top: 1px dotted #ccc; padding-top: 5px; }}
        .keyframe {{ text-align: center; margin-bottom: {'10px' if is_concise else '30px'}; }}
        .keyframe img {{ max-width: 100%; max-height: {'150px' if is_concise else '300px'}; border: {'1px solid #ddd' if is_concise else '2px solid #e8eaf6'}; border-radius: {'0' if is_concise else '8px'}; }}
        .keyframe-caption {{ color: {'#2962FF' if is_concise else '#3f51b5'}; font-weight: {'bold' if is_concise else 'normal'}; font-size: {'9pt' if is_concise else '10pt'}; margin-top: 5px; font-style: {'normal' if is_concise else 'italic'}; }}
        .cmap-main {{ color: #1a237e; font-weight: bold; }}
        .cmap-sub {{ color: #f57c00; font-weight: bold; }}
        .cmap-detail {{ color: #2e7d32; font-weight: bold; }}
        .page-break {{ {'display: none;' if is_concise else 'border-top: 1px solid white; display: block; border-bottom: white 1px solid; page-break-after: always;'} }}
        .header-title {{ text-align: right; color: #2962FF; font-weight: bold; font-size: 9pt; border-bottom: 1px solid #2962FF; padding-bottom: 3px; margin-bottom: {'10px' if is_concise else '20px'}; display: {'none' if not is_concise else 'block'}; }}
        """,
        "</style>",
        "</head>",
        "<body>",
        "<div id='footerContent' style='text-align: center; color: #888; font-size: 9pt;'>",
        "    EduSummarize - Page <pdf:pagenumber>",
        "</div>"
    ]
    
    # Header & Title / Cover Page
    if is_concise:
        html.append("<div class='header-title'>EduSummarize</div>")
        html.append(f"<h1>{_sanitize(title)}</h1>")
    else:
        # Beautiful Dedicated Cover Page for Detailed Mode
        html.append("<div align='center' style='padding-top: 250px;'>")
        html.append("<h1 align='center' style='border: none; font-size: 42pt; color: #1a237e; margin-bottom: 5px; padding-bottom: 0;'>EduSummarize</h1>")
        html.append("<div align='center' style='font-size: 14pt; color: #5c6bc0; font-family: Helvetica, sans-serif; letter-spacing: 2px; text-transform: uppercase;'>Comprehensive Lecture Notes</div>")
        html.append("<div style='height: 50px;'></div>")
        html.append(f"<div align='center' style='font-size: 26pt; font-weight: bold; color: #212121; line-height: 1.4; border-top: 3px solid #e8eaf6; border-bottom: 3px solid #e8eaf6; padding: 30px; margin-left: 40px; margin-right: 40px;'>{_sanitize(title)}</div>")
        html.append("</div>")
        html.append("<div class='page-break'></div>")
    
    # Summary (converted from Markdown)
    if summary:
        sanitized_summary = _sanitize(summary)
        # Using markdown library to parse ##, ###, bullet points naturally
        try:
            html_summary = markdown.markdown(sanitized_summary)
            html.append(html_summary)
        except Exception as e:
            logger.warning(f"Markdown parsing failed, rendering as raw text: {e}")
            html.append(f"<pre style='white-space: pre-wrap;'>{sanitized_summary}</pre>")
            
    # Key Timestamps
    if moments:
        html.append("<h2>Key Timestamps</h2><ul>")
        for m in moments:
            topic = _sanitize(m.get("title", m.get("topic", "")))
            ts = m.get("time", "")
            if not ts:
                raw = m.get("timestamp", 0)
                if isinstance(raw, (int, float)):
                    mins = int(raw) // 60
                    secs = int(raw) % 60
                    ts = f"{mins:02d}:{secs:02d}"
                else:
                    ts = str(raw)
            html.append(f"<li><span class='timestamp'>[{ts}]</span> {topic}</li>")
        html.append("</ul>")
        
    # Formulas & Definitions
    if formulas:
        html.append("<div class='page-break'></div>")
        html.append("<h2>Key Formulas & Definitions</h2>")
        for item in formulas:
            item_type = str(item.get("type", "definition")).upper()
            name = _sanitize(str(item.get("name", "")))
            raw_content = item.get("content", item.get("definition", item.get("description", item.get("formula", item.get("meaning", "")))))
            content = _sanitize(str(raw_content))
            raw_exp = item.get("explanation", item.get("description", item.get("example", item.get("context", item.get("details", "")))))
            explanation = _sanitize(str(raw_exp))
            
            html.append("<div class='formula-box'>")
            html.append(f"<div class='formula-title'>[{item_type}] {name}</div>")
            if content:
                html.append(f"<div style='margin-bottom: 5px; color: #444;'>{content}</div>")
            if explanation:
                html.append(f"<div style='color: #777; font-style: italic; font-size: 9.5pt;'>&rarr; {explanation}</div>")
            html.append("</div>")
            
    # Keyframes
    if keyframe_metadata and keyframes_dir and os.path.exists(keyframes_dir):
        html.append("<div class='page-break'></div>")
        html.append("<h2>Key Visual Frames</h2>")
        
        vtype = str(keyframe_metadata[0].get("video_type", "auto")) if keyframe_metadata else "auto"
        html.append(f"<p style='color: #777; font-style: italic;'>Extracted {len(keyframe_metadata)} keyframes (type: {vtype})</p>")
        
        if is_concise:
            # Dense 2x2 grid for concise mode via simple table
            html.append("<table width='100%' cellpadding='5'><tr>")
            for idx, item in enumerate(keyframe_metadata):
                if idx > 0 and idx % 2 == 0:
                    html.append("</tr><tr>")
                    
                img_path = os.path.join(keyframes_dir, str(item.get("file_name", "")))
                timestamp = str(item.get("timestamp", "??:??"))
                
                safe_img = img_path.replace("\\", "/") if os.path.exists(img_path) else ""
                img_tag = f"<img src='{safe_img}' style='max-height: 140px; border: 1px solid #ddd;' />" if safe_img else "(no image)"
                
                html.append(f"<td width='50%' style='text-align: center; vertical-align: top;'>")
                html.append(f"{img_tag}<br><span style='color: #2962FF; font-weight: bold; font-size: 8pt;'>[{timestamp}]</span>")
                html.append("</td>")
            
            # Pad empty cells if uneven
            if len(keyframe_metadata) % 2 != 0:
                html.append("<td width='50%'></td>")
            html.append("</tr></table>")
            
        else:
            # Detailed mode renders full vertical stack
            for item in keyframe_metadata:
                img_path = os.path.join(keyframes_dir, str(item.get("file_name", "")))
                timestamp = str(item.get("timestamp", "??:??"))
                fname = str(item.get("file_name", ""))
                
                html.append("<div class='keyframe'>")
                if os.path.exists(img_path):
                    safe_img_path = img_path.replace("\\", "/")
                    html.append(f"<img src='{safe_img_path}' />")
                else:
                    html.append("<p style='color: #999;'>(image not found)</p>")
                html.append(f"<div class='keyframe-caption'>[{timestamp}] {fname}</div>")
                html.append("</div>")
            
    # Concept Map
    if cmap_data and cmap_data.get("nodes"):
        html.append("<div class='page-break'></div>")
        html.append("<h2>Concept Map Analysis</h2>")
        
        cmap_title = _sanitize(str(cmap_data.get("title", "")))
        if cmap_title:
            html.append(f"<h3>{cmap_title}</h3>")
            
        nodes = cmap_data.get("nodes", [])
        edges = cmap_data.get("edges", [])
        
        if nodes:
            html.append("<ul>")
            for n in nodes:
                ntype = n.get("type", "detail")
                label = _sanitize(str(n.get("label", "")))
                css_class = f"cmap-{ntype}"
                html.append(f"<li><span class='{css_class}'>{label}</span> ({ntype})</li>")
            html.append("</ul>")
            
        if edges:
            html.append("<h3>Relationships</h3><ul>")
            for edge in edges:
                raw_from = edge.get("from", edge.get("source", ""))
                raw_to = edge.get("to", edge.get("target", ""))
                from_label = next((n.get("label", raw_from) for n in nodes if n.get("id") == raw_from), raw_from)
                to_label = next((n.get("label", raw_to) for n in nodes if n.get("id") == raw_to), raw_to)
                rel = edge.get("label", edge.get("relationship", "relates to"))
                
                text = _sanitize(f"{str(from_label)} <b>&#11138;</b> [{str(rel)}] <b>&#10142;</b> {str(to_label)}")
                html.append(f"<li>{text}</li>")
            html.append("</ul>")

    # MCQs
    if mcqs:
        html.append("<div class='page-break'></div>")
        html.append("<h2>Multiple Choice Questions</h2>")
        
        for i, mcq in enumerate(mcqs, 1):
            question = _sanitize(str(mcq.get("question", "")))
            options = mcq.get("options", {})
            answer = str(mcq.get("answer", ""))
            explanation = _sanitize(str(mcq.get("explanation", "")))
            
            html.append("<div class='mcq-box'>")
            html.append(f"<div class='mcq-q'>Q{i}. {question}</div>")
            
            html.append("<ul style='list-style-type: none; padding-left: 15px;'>")
            if isinstance(options, dict):
                for key in ["A", "B", "C", "D"]:
                    if key in options:
                        html.append(f"<li><b>{key})</b> {_sanitize(str(options[key]))}</li>")
            elif isinstance(options, list):
                labels = ["A", "B", "C", "D"]
                for j, opt in enumerate(options):
                    if j < len(labels):
                        html.append(f"<li><b>{labels[j]})</b> {_sanitize(str(opt))}</li>")
            html.append("</ul>")
            
            html.append(f"<div class='mcq-ans'>Answer: {answer}</div>")
            if explanation:
                html.append(f"<div style='margin-top: 5px; color: #666; font-size: 9.5pt;'>{explanation}</div>")
            html.append("</div>")

    html.append("</body></html>")
    
    html_str = "\n".join(html)
    
    # Write PDF using xhtml2pdf
    try:
        with open(output_path, "w+b") as result_file:
            pisa_status = pisa.CreatePDF(html_str, dest=result_file)
            
        if pisa_status.err:
            logger.error(f"Error generating PDF. Using fallback blank doc. Engine returned error code.")
        else:
            logger.info(f"PDF exported successfully via HTML engine: {output_path}")
    except Exception as e:
        logger.error(f"Failed to compile PDF via HTML engine: {e}")
        
    return output_path


def export_docx(content: str, output_path: str, title: str = "Lecture Notes"):
    """Export content to a formatted DOCX file."""
    from docx import Document
    from docx.shared import Pt, RGBColor
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    
    doc = Document()
    title_para = doc.add_heading(title, level=0)
    title_para.alignment = WD_ALIGN_PARAGRAPH.CENTER
    
    lines = content.split("\n")
    skip_mermaid = False
    
    for line in lines:
        stripped = line.strip()
        if not stripped:
            doc.add_paragraph("")
            continue
        if stripped.startswith("```mermaid"):
            skip_mermaid = True
            p = doc.add_paragraph("[Concept map diagram - view in markdown viewer]")
            p.runs[0].italic = True
            p.runs[0].font.color.rgb = RGBColor(128, 128, 128)
            continue
        if stripped.startswith("```") and skip_mermaid:
            skip_mermaid = False
            continue
        if skip_mermaid:
            continue
        if stripped.startswith("## "):
            doc.add_heading(stripped[3:], level=2)
            continue
        if stripped.startswith("### "):
            doc.add_heading(stripped[4:], level=3)
            continue
        if stripped.startswith("=" * 10):
            p = doc.add_paragraph()
            p.add_run("-" * 50).font.color.rgb = RGBColor(200, 200, 200)
            continue
        if '▶' in stripped or stripped.startswith(">"):
            p = doc.add_paragraph()
            run = p.add_run(stripped)
            run.font.color.rgb = RGBColor(0, 120, 60)
            run.font.size = Pt(10)
            continue
        if re.match(r'Q\d+\.', stripped):
            p = doc.add_paragraph()
            run = p.add_run(stripped)
            run.bold = True
            continue
        if '✅' in stripped:
            p = doc.add_paragraph()
            run = p.add_run(stripped)
            run.font.color.rgb = RGBColor(0, 150, 0)
            run.bold = True
            continue
        doc.add_paragraph(stripped)
    
    doc.save(output_path)
    logger.info(f"DOCX exported: {output_path}")
    return output_path
