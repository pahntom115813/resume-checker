"""
Automated test suite for AI Resume Checker core pipeline.
Tests universal parsing (PDF, DOCX, PPTX, RTF, ODT, HTML, MD, TXT, CSV, JSON,
XML, PNG OCR), symbol-safe skill extraction, header-aware section detection,
student checks, typo detection, semantic matching, and bullet rewrites.
"""

import io
import json
import sys
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core.checker import check_resume_quality
from core.extractor import extract_info, extract_skills_from_text
from core.feedback import generate_feedback
from core.matcher import calculate_match_score, get_semantic_engine_status
from core.parser import parse_resume_detailed

SAMPLE_RESUME = """Aarav Sharma
aarav.sharma@example.com | +91 98765 43210 | linkedin.com/in/aarav-sharma | github.com/aaravsharma

SUMMARY
Final-year B.Tech Computer Science student building backend APIs and data pipelines.

EDUCATION
B.Tech in Computer Science & Engineering, ABC Institute (2022 - 2026)
CGPA: 8.6 / 10.0

TECHNICAL SKILLS
Python, C++, C#, .NET, CI/CD, SQL, React, FastAPI, Docker, Git, PostgreSQL

PROJECTS
Smart Campus Attendance System (Jan 2025 - Apr 2025)
- Built a REST API with FastAPI and PostgreSQL serving 450+ students and cutting roll-call time by 60%.
- Worked on face recognition module with Python and OpenCV.

INTERNSHIP EXPERIENCE
Software Intern, FinEdge Labs (May 2025 - Jul 2025)
- Responsible for optimizing SQL queries across internal tools.
- Optimized dashboard latency from 4.2s to 1.1s for 30+ analysts.
"""

SAMPLE_JD = """Backend Python Intern
Seeking a fresher strong in Python, SQL, FastAPI, Docker, REST API, Git, PostgreSQL, and AWS.
Bonus: Redis, Kubernetes, CI/CD, Pytest.
"""


def test_skill_matching_handles_symbols_and_avoids_false_positives():
    text = "Skills: Python, C++, C#, .NET, CI/CD, Node.js, Go, R programming. We want to go fast and get a job."
    found = set(extract_skills_from_text(text))
    assert {"python", "c++", "c#", ".net", "ci/cd", "node.js", "go", "r programming"}.issubset(found)

    plain = "I want to go to college and see a nice movie."
    assert "go" not in extract_skills_from_text(plain)
    assert "c" not in extract_skills_from_text(plain)


def test_extractor_student_profile_sections_and_typos():
    text = SAMPLE_RESUME + "\nI have strong experiance in pyhton and managment.\n"
    info = extract_info(text, mode="auto")
    assert info["is_student"] is True
    assert info["email"] == "aarav.sharma@example.com"
    assert info["has_linkedin"] is True
    assert info["has_github"] is True
    assert info["gpa"].startswith("8.6")
    assert info["sections"]["Education"] is True
    assert info["sections"]["Skills"] is True
    assert info["sections"]["Projects"] is True
    assert info["sections"]["Experience"] is True
    assert info["metric_count"] >= 3
    typo_words = {w.lower() for w, _ in info["typos"]}
    assert {"experiance", "pyhton", "managment"}.issubset(typo_words)


def test_checker_and_feedback_produce_actionable_rewrites():
    info = extract_info(SAMPLE_RESUME, mode="student")
    issues = check_resume_quality(SAMPLE_RESUME, info)
    categories = {i["category"] for i in issues}
    assert "Weak Language" in categories
    assert "Bullet Quality" in categories

    fb = generate_feedback(info, issues)
    assert len(fb["positives"]) >= 3
    assert len(fb["priority_actions"]) >= 1
    assert len(fb["bullet_rewrites"]) >= 1
    assert any("worked on" in r["original"].lower() or "responsible for" in r["original"].lower() for r in fb["bullet_rewrites"])


def test_parse_txt_md_html_csv_json_xml():
    # TXT
    m = parse_resume_detailed(SAMPLE_RESUME.encode("utf-8"), "resume.txt")
    assert "Aarav Sharma" in m["text"] and not m["error"]

    # Markdown
    md = "# Aarav Sharma\n**Python** developer — [GitHub](https://github.com/aaravsharma)".encode("utf-8")
    m = parse_resume_detailed(md, "resume.md")
    assert "Aarav Sharma" in m["text"] and "#" not in m["text"]

    # HTML
    html_bytes = b"<html><head><style>body{color:red;}</style></head><body><h1>Aarav Sharma</h1><p>Python Developer</p></body></html>"
    m = parse_resume_detailed(html_bytes, "resume.html")
    assert "Python Developer" in m["text"] and "color:red" not in m["text"]

    # CSV
    csv_bytes = b"Section,Content\nSkills,Python SQL Docker\n"
    m = parse_resume_detailed(csv_bytes, "resume.csv")
    assert "Python SQL Docker" in m["text"] and m["has_tables"] is True

    # JSON
    js = json.dumps({"name": "Aarav Sharma", "skills": ["Python", "SQL"]}).encode("utf-8")
    m = parse_resume_detailed(js, "resume.json")
    assert "Aarav Sharma" in m["text"] and "Python" in m["text"]

    # XML
    xml = b"<resume><name>Aarav Sharma</name><skill>Docker</skill></resume>"
    m = parse_resume_detailed(xml, "resume.xml")
    assert "Docker" in m["text"]


def test_parse_docx_with_header_and_table():
    from docx import Document

    buf = io.BytesIO()
    doc = Document()
    doc.sections[0].header.paragraphs[0].text = "header@example.com"
    doc.add_heading("Aarav Sharma", 0)
    doc.add_paragraph("Python and FastAPI Developer")
    tbl = doc.add_table(rows=1, cols=2)
    tbl.cell(0, 0).text = "Skill"
    tbl.cell(0, 1).text = "Docker"
    doc.save(buf)

    m = parse_resume_detailed(buf.getvalue(), "resume.docx")
    assert "Aarav Sharma" in m["text"]
    assert "Docker" in m["text"]
    assert m["has_tables"] is True
    assert m["has_header_footer_text"] is True


def test_parse_pptx():
    from pptx import Presentation

    buf = io.BytesIO()
    prs = Presentation()
    slide = prs.slides.add_slide(prs.slide_layouts[1])
    slide.shapes.title.text = "Aarav Sharma Resume"
    slide.placeholders[1].text = "Python, FastAPI, Docker, SQL"
    prs.save(buf)

    m = parse_resume_detailed(buf.getvalue(), "resume.pptx")
    assert "Aarav Sharma" in m["text"] and "Docker" in m["text"]
    assert m["warnings"]


def test_parse_rtf_and_odt():
    rtf = rb"{\rtf1\ansi Aarav Sharma \par Python Developer \par Skills: SQL, Docker}"
    m = parse_resume_detailed(rtf, "resume.rtf")
    assert "Python Developer" in m["text"]

    odt_buf = io.BytesIO()
    with zipfile.ZipFile(odt_buf, "w") as zf:
        zf.writestr(
            "content.xml",
            '<office:document-content xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0" '
            'xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0">'
            '<office:body><office:text><text:p>Aarav Sharma</text:p>'
            '<text:p>Python FastAPI Developer</text:p></office:text></office:body></office:document-content>',
        )
    m = parse_resume_detailed(odt_buf.getvalue(), "resume.odt")
    assert "Python FastAPI Developer" in m["text"]


def test_parse_pdf_text_and_scanned_ocr():
    import pymupdf as fitz

    # Text PDF
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), "Aarav Sharma\naarav@example.com\nEDUCATION\nB.Tech Computer Science\nSKILLS\nPython, Docker, SQL\nPROJECTS\nBuilt a FastAPI backend serving 500 users.")
    pdf_bytes = doc.tobytes()
    doc.close()

    m = parse_resume_detailed(pdf_bytes, "resume.pdf")
    assert "Aarav Sharma" in m["text"]
    assert "FastAPI" in m["text"]
    assert m["used_ocr"] is False

    # Image resume (PNG -> offline OCR)
    from PIL import Image, ImageDraw, ImageFont

    img = Image.new("RGB", (900, 320), "white")
    draw = ImageDraw.Draw(img)
    try:
        font = ImageFont.truetype("arial.ttf", 34)
    except Exception:
        font = ImageFont.load_default()
    draw.text((40, 40), "AARAV SHARMA", fill="black", font=font)
    draw.text((40, 110), "Skills: Python, SQL, Docker, FastAPI", fill="black", font=font)
    draw.text((40, 180), "Education: B.Tech Computer Science 2026", fill="black", font=font)
    img_buf = io.BytesIO()
    img.save(img_buf, format="PNG")

    m_img = parse_resume_detailed(img_buf.getvalue(), "resume.png")
    assert m_img["used_ocr"] is True
    assert "python" in m_img["text"].lower()


def test_matcher_tfidf_and_onnx_if_present():
    # Always verify TF-IDF offline fallback
    res_tf = calculate_match_score(SAMPLE_RESUME, SAMPLE_JD, enable_semantic=False, allow_download=False)
    assert 0 <= res_tf["match_score"] <= 100
    assert "python" in res_tf["matched_skills"]
    assert "aws" in res_tf["missing_skills"]
    assert "TF-IDF" in res_tf["semantic_backend"]

    # If ONNX model was downloaded, verify neural matching works
    if get_semantic_engine_status()["available"]:
        res_nn = calculate_match_score(SAMPLE_RESUME, SAMPLE_JD, enable_semantic=True, allow_download=False)
        assert 0 <= res_nn["match_score"] <= 100
        assert "MiniLM" in res_nn["semantic_backend"]
        assert res_nn["semantic_score"] > 30
