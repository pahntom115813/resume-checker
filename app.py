"""
Local Streamlit UI for checking resumes and matching job descriptions.
"""

import html
import json
import sys
from pathlib import Path

# Ensure app root is on sys.path (works both from source and PyInstaller _MEIPASS)
_ROOT = Path(__file__).resolve().parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

import streamlit as st

st.set_page_config(
    page_title="Resume Checker",
    page_icon=None,
    layout="wide",
    initial_sidebar_state="expanded",
)

from core.checker import check_resume_quality
from core.extractor import extract_info
from core.feedback import enhance_with_ollama, generate_feedback, get_ollama_models
from core.matcher import calculate_match_score, get_semantic_engine_status
from core.parser import (
    get_supported_extensions,
    is_ocr_available,
    parse_resume_detailed,
)

# Offline SVG brand icon (zero external requests!)
_LOGO_SVG = """
<div style="display:flex;align-items:center;gap:12px;margin-bottom:0.5rem;">
  <svg width="46" height="46" viewBox="0 0 64 64" xmlns="http://www.w3.org/2000/svg">
    <defs>
      <linearGradient id="g" x1="0" y1="0" x2="1" y2="1">
        <stop offset="0%" stop-color="#4f46e5"/>
        <stop offset="100%" stop-color="#7c3aed"/>
      </linearGradient>
    </defs>
    <rect x="8" y="4" width="40" height="52" rx="7" fill="url(#g)"/>
    <rect x="16" y="16" width="24" height="4" rx="2" fill="#e0e7ff"/>
    <rect x="16" y="25" width="20" height="4" rx="2" fill="#c7d2fe"/>
    <rect x="16" y="34" width="16" height="4" rx="2" fill="#c7d2fe"/>
    <circle cx="46" cy="46" r="13" fill="#10b981" stroke="#ffffff" stroke-width="3"/>
    <path d="M40.5 46l4 4 8-8.5" fill="none" stroke="#ffffff" stroke-width="3.2" stroke-linecap="round" stroke-linejoin="round"/>
  </svg>
  <div>
    <div style="font-size:1.1rem;font-weight:800;line-height:1.1;">Resume Checker</div>
    <div style="font-size:0.75rem;color:#64748b;">v1.0.0</div>
  </div>
</div>
"""

_SAMPLE_RESUME = """Aarav Sharma
aarav.sharma@example.com | +91 98765 43210 | linkedin.com/in/aarav-sharma | github.com/aaravsharma

SUMMARY
Final-year B.Tech Computer Science student passionate about backend engineering and machine learning. Seeking a Software Engineer Internship to build reliable APIs and data tools.

EDUCATION
B.Tech in Computer Science & Engineering, ABC Institute of Technology (2022 - 2026)
CGPA: 8.6 / 10.0

TECHNICAL SKILLS
Python, C++, SQL, JavaScript, React, FastAPI, Docker, Git, PostgreSQL, Pandas, Scikit-learn, Linux

PROJECTS
Smart Campus Attendance App (Jan 2025 - Apr 2025)
- Built a REST API with FastAPI and PostgreSQL serving 450+ students and reducing roll-call time by 60%.
- Worked on face recognition pipeline using Python and OpenCV.
- Containerized backend with Docker and automated tests using Pytest.

Personal Finance Dashboard (Aug 2024 - Nov 2024)
- Responsible for creating React charts and CSV import features for tracking monthly expenses.
- I helped my friends track budgets easily and improved page load speed by 35%.

INTERNSHIP EXPERIENCE
Software Engineering Intern, FinEdge Labs (May 2025 - Jul 2025)
- Optimized SQL reporting queries, cutting dashboard load latency from 4.2s to 1.1s.
- Fixed bugs and participated in Agile sprint planning with a 5-member team.

CERTIFICATIONS & ACHIEVEMENTS
- AWS Cloud Practitioner Essentials (2024)
- Winner, Smart India Campus Hackathon (2024)
"""

_SAMPLE_JD = """Software Engineer Intern (Backend & Python)
We are looking for a Computer Science student or fresher strong in Python, SQL, REST APIs, and Git.
Responsibilities:
- Design, build, and test scalable backend microservices using FastAPI or Django.
- Optimize PostgreSQL or MongoDB queries for performance and reliability.
- Deploy services with Docker and CI/CD pipelines (GitHub Actions) on AWS or GCP.
- Collaborate in an Agile team with strong communication and problem-solving skills.
Bonus: Redis, Kubernetes, unit testing (Pytest), Machine Learning basics.
"""

# Custom CSS
st.markdown("""
<style>
.block-container { padding-top: 1.4rem; padding-bottom: 2rem; }
.hero-title {
    font-size: 2.5rem;
    font-weight: 800;
    background: linear-gradient(135deg, #4f46e5, #7c3aed, #06b6d4);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
    text-align: center;
    margin-bottom: 0.2rem;
}
.hero-sub {
    text-align: center;
    color: #64748b;
    font-size: 0.98rem;
    margin-bottom: 1.4rem;
}
.score-card {
    border-radius: 16px;
    padding: 1.15rem 0.9rem;
    text-align: center;
    color: white;
    box-shadow: 0 6px 18px rgba(15, 23, 42, 0.12);
    margin-bottom: 0.4rem;
}
.score-num { font-size: 2.35rem; font-weight: 800; line-height: 1.05; }
.score-label { font-size: 0.85rem; opacity: 0.92; margin-top: 0.25rem; font-weight: 600; }
.score-sub { font-size: 0.72rem; opacity: 0.82; margin-top: 0.15rem; }
.badge {
    display: inline-block;
    padding: 4px 11px;
    border-radius: 999px;
    font-size: 0.78rem;
    font-weight: 600;
    margin: 3px 3px 3px 0;
}
.badge-green  { background: #d1fae5; color: #065f46; }
.badge-red    { background: #fee2e2; color: #991b1b; }
.badge-blue   { background: #dbeafe; color: #1e40af; }
.badge-purple { background: #ede9fe; color: #5b21b6; }
.badge-yellow { background: #fef3c7; color: #92400e; }
.info-card {
    background: #f8fafc;
    border: 1px solid #e2e8f0;
    border-radius: 12px;
    padding: 1rem 1.1rem;
    margin-bottom: 0.75rem;
}
.rewrite-box {
    border-left: 4px solid #6366f1;
    background: #f8fafc;
    border-radius: 0 10px 10px 0;
    padding: 0.85rem 1rem;
    margin-bottom: 0.85rem;
}
.priority-card {
    border-left: 4px solid #ef4444;
    background: #fff7ed;
    border-radius: 0 10px 10px 0;
    padding: 0.75rem 1rem;
    margin-bottom: 0.6rem;
}
.priority-med {
    border-left-color: #f59e0b;
    background: #fefce8;
}
.bar-row { margin-bottom: 0.6rem; }
.bar-track {
    width: 100%;
    height: 10px;
    background: #e2e8f0;
    border-radius: 999px;
    overflow: hidden;
}
.bar-fill { height: 100%; border-radius: 999px; }
[data-testid="stFileUploader"] section {
    border: 2px dashed #6366f1 !important;
    border-radius: 12px !important;
    background: #f8fafc;
}
.stTabs [data-baseweb="tab"] { font-weight: 600; padding: 8px 16px; }
</style>
""", unsafe_allow_html=True)


def main():
    supported_exts = get_supported_extensions()
    sem_status = get_semantic_engine_status()
    ocr_ready = is_ocr_available()

    # Sidebar
    with st.sidebar:
        st.markdown(_LOGO_SVG, unsafe_allow_html=True)
        st.divider()

        st.markdown("### Mode")
        mode_label = st.radio(
            "Tailor feedback for:",
            ["Auto-detect", "Student / Fresher", "Experienced"],
            index=0,
            help="Student mode values Projects, CGPA, 1-page length, and internships fairly.",
        )
        mode_map = {
            "Auto-detect": "auto",
            "Student / Fresher": "student",
            "Experienced": "experienced",
        }
        mode = mode_map[mode_label]

        st.markdown("### Options")
        enable_semantic = st.checkbox(
            "Semantic AI Job Match",
            value=True,
            help="Uses local all-MiniLM-L6-v2 ONNX model (~23 MB) when available, else TF-IDF cosine.",
        )
        show_raw = st.checkbox("Show extracted raw text", value=False)

        st.divider()
        st.markdown("### Engine Status")
        if sem_status["available"]:
            st.success(f"AI Matcher: Ready ({sem_status['size_mb']} MB)")
        else:
            st.info("AI Matcher: Offline TF-IDF mode (downloads 23 MB ONNX model on first online match)")

        if ocr_ready:
            st.success("Offline OCR: Ready (scans & images)")
        else:
            st.warning("Offline OCR: Not installed")

        # Optional local Ollama integration
        ollama_models = get_ollama_models()
        selected_ollama = None
        if ollama_models:
            st.success(f"Ollama detected ({len(ollama_models)} model(s))")
            use_ollama = st.checkbox("Enable Ollama AI Rewrite Coach", value=False)
            if use_ollama:
                selected_ollama = st.selectbox("Ollama model", ollama_models)

        st.divider()
        st.markdown("### Supported Files")
        st.caption(
            "PDF (text & scanned), DOCX, DOC, RTF, ODT, PPTX, "
            "TXT, MD, HTML, CSV, TSV, JSON, XML, "
            "PNG, JPG, JPEG, WEBP, BMP, TIFF"
        )
        st.divider()
        st.caption("Runs locally on this machine. Nothing is uploaded anywhere.")

    # Header
    st.markdown('<div class="hero-title">Resume Checker</div>', unsafe_allow_html=True)
    st.markdown(
        '<div class="hero-sub">Check formatting, content, ATS readability, and job-description match locally.</div>',
        unsafe_allow_html=True,
    )

    # Input Row
    col_up, col_jd = st.columns([1, 1], gap="large")

    with col_up:
        st.markdown("#### Upload Resume")
        uploaded_file = st.file_uploader(
            "Upload resume",
            type=supported_exts,
            help="Supports PDF, DOCX, DOC, RTF, ODT, PPTX, TXT, MD, HTML, CSV/JSON/XML, and images (OCR).",
            label_visibility="collapsed",
        )
        if uploaded_file:
            size_kb = round(uploaded_file.size / 1024, 1)
            st.success(f"Loaded: **{uploaded_file.name}** ({size_kb} KB)")

    with col_jd:
        st.markdown("#### Job Description (optional)")
        jd_file = st.file_uploader(
            "Upload JD file",
            type=supported_exts,
            key="jd_uploader",
            help="Optional: upload a job description PDF/DOCX/TXT/image",
            label_visibility="collapsed",
        )
        job_desc_input = st.text_area(
            "Job Description text",
            value=st.session_state.get("sample_jd", ""),
            height=115,
            placeholder="Paste target job description here for ATS match score & skill gap analysis...",
            label_visibility="collapsed",
        )

    btn_col1, btn_col2 = st.columns([3, 1])
    with btn_col1:
        analyze_clicked = st.button(
            "Analyze Resume",
            type="primary",
            use_container_width=True,
            disabled=(uploaded_file is None and "sample_resume" not in st.session_state),
        )
    with btn_col2:
        sample_clicked = st.button("Load Sample Resume", use_container_width=True)

    if sample_clicked:
        st.session_state["sample_resume"] = _SAMPLE_RESUME
        st.session_state["sample_jd"] = _SAMPLE_JD
        st.session_state["run_sample"] = True
        st.rerun()

    # Determine whether we are running on uploaded file or sample
    use_sample = False
    if uploaded_file is not None and analyze_clicked:
        st.session_state.pop("sample_resume", None)
        st.session_state.pop("run_sample", None)
    elif st.session_state.get("run_sample") and "sample_resume" in st.session_state:
        use_sample = True
        st.session_state["run_sample"] = False
    elif analyze_clicked and uploaded_file is None and "sample_resume" in st.session_state:
        use_sample = True

    if uploaded_file is None and "sample_resume" not in st.session_state:
        _show_landing()
        return

    if not analyze_clicked and not use_sample:
        # Show last cached result if present
        if "last_result" in st.session_state and st.session_state.get("last_filename") == (
            uploaded_file.name if uploaded_file else "sample_resume.txt"
        ):
            _display_results(**st.session_state["last_result"], show_raw=show_raw, ollama_model=selected_ollama)
            return
        st.info("Click **Analyze Resume** to run the check.")
        return

    # Run Analysis Pipeline
    with st.status("Analyzing your resume locally...", expanded=True) as status:
        if use_sample:
            st.write("Loading sample resume...")
            parse_meta = {
                "text": st.session_state["sample_resume"],
                "filename": "sample_student_resume.txt",
                "file_type": "txt",
                "size_bytes": len(st.session_state["sample_resume"].encode("utf-8")),
                "page_count": 1,
                "used_ocr": False,
                "has_tables": False,
                "has_images": False,
                "has_header_footer_text": False,
                "has_multi_column": False,
                "warnings": [],
                "error": "",
            }
        else:
            st.write(f"Parsing **{uploaded_file.name}**...")
            parse_meta = parse_resume_detailed(uploaded_file)

        if parse_meta.get("error") and len(parse_meta.get("text", "").strip()) < 30:
            status.update(label="Could not read file", state="error")
            st.error(parse_meta["error"])
            return

        resume_text = parse_meta.get("text", "")
        if len(resume_text.strip()) < 30:
            status.update(label="Not enough text found", state="error")
            st.error(
                "Very little readable text could be extracted from this file. "
                "If it is a photo or scan, ensure the text is sharp and high-resolution."
            )
            return

        # Parse optional JD file
        job_desc = job_desc_input.strip()
        if jd_file is not None:
            st.write(f"Parsing job description (**{jd_file.name}**)...")
            jd_meta = parse_resume_detailed(jd_file)
            if jd_meta.get("text"):
                job_desc = (jd_meta["text"] + "\n" + job_desc).strip()

        st.write("Extracting sections, skills, and bullets...")
        info = extract_info(resume_text, mode=mode)

        st.write("Running checks...")
        issues = check_resume_quality(resume_text, info, parse_meta)

        match_data = None
        if job_desc:
            st.write("Matching against job description...")
            match_data = calculate_match_score(
                resume_text,
                job_desc,
                enable_semantic=enable_semantic,
                allow_download=True,
            )

        st.write("Preparing suggestions...")
        feedback = generate_feedback(info, issues, match_data, parse_meta)

        status.update(label="Done.", state="complete", expanded=False)

    payload = {
        "resume_text": resume_text,
        "parse_meta": parse_meta,
        "info": info,
        "issues": issues,
        "match_data": match_data,
        "feedback": feedback,
        "job_desc": job_desc,
    }
    st.session_state["last_result"] = payload
    st.session_state["last_filename"] = parse_meta["filename"]

    _display_results(**payload, show_raw=show_raw, ollama_model=selected_ollama)


#  RESULTS DASHBOARD

def _display_results(resume_text, parse_meta, info, issues, match_data, feedback, job_desc, show_raw, ollama_model):
    st.divider()

    profile_tag = "Student / Fresher" if info.get("is_student") else "Experienced"
    candidate_name = info.get("name") or parse_meta.get("filename", "Resume")
    st.markdown(f"## Results for **{html.escape(candidate_name)}**")
    st.caption(
        f"Mode: **{profile_tag}**  |  File: **{parse_meta.get('filename')}** "
        f"({parse_meta.get('file_type', '').upper()}, {parse_meta.get('page_count', 1)} page(s))"
        + ("  |  Extracted via OCR" if parse_meta.get("used_ocr") else "")
    )

    for w in parse_meta.get("warnings", []):
        st.warning(w)

    # Score Calculations
    quality = _quality_score(issues)
    completeness = info.get("completeness_score", 0)
    ats_checks = feedback.get("ats_checklist", [])
    ats_score = int(round(sum(1 for c in ats_checks if c["ok"]) / max(1, len(ats_checks)) * 100))
    overall = _overall_score(quality, completeness, ats_score, match_data)

    cols = st.columns(5 if match_data else 4)
    _score_card(cols[0], overall, "Overall Score", _grade_label(overall), _score_color(overall))
    _score_card(cols[1], quality, "Writing Quality", f"{sum(1 for i in issues if i['severity']=='error')} errors", _score_color(quality))
    _score_card(cols[2], completeness, "Completeness", f"{info.get('word_count', 0)} words", _score_color(completeness))
    _score_card(cols[3], ats_score, "ATS Ready", f"{sum(1 for c in ats_checks if c['ok'])}/{len(ats_checks)} passed", _score_color(ats_score))
    if match_data:
        ms = match_data.get("match_score", 0)
        _score_card(cols[4], ms, "Job Match", match_data.get("semantic_backend", "").split()[0], _score_color(ms))

    st.markdown("<br>", unsafe_allow_html=True)

    # Tabs
    tab_names = [
        "Priority Fixes",
        f"Problems ({len(issues)})",
        "Bullet Rewrites",
        "Skills",
        "ATS & Sections",
        "Strengths",
    ]
    if match_data:
        tab_names.insert(1, f"Job Match ({match_data['match_score']}%)")

    tabs = st.tabs(tab_names)
    idx = 0

    # Priority Fixes
    with tabs[idx]:
        idx += 1
        st.markdown("### Top Actions That Boost Your Score Most")
        priority = feedback.get("priority_actions", [])
        if not priority:
            st.success("No high-priority issues found. Focus on tailoring your bullets to each role.")
        else:
            for i, act in enumerate(priority, 1):
                cls = "priority-card" if act["impact"] == "HIGH" else "priority-card priority-med"
                badge_cls = "badge-red" if act["impact"] == "HIGH" else "badge-yellow"
                st.markdown(
                    f'<div class="{cls}">'
                    f'<span class="badge {badge_cls}">#{i} {act["impact"]} IMPACT</span> '
                    f'<strong>{html.escape(act["title"])}</strong><br>'
                    f'<span style="color:#334155;">{html.escape(act["detail"])}</span>'
                    f'</div>',
                    unsafe_allow_html=True,
                )

        # Mini Score Breakdown bars
        st.markdown("### Score Breakdown")
        _progress_bar("Writing & Impact Quality", quality)
        _progress_bar("Section Completeness", completeness)
        _progress_bar("ATS Parseability", ats_score)
        if match_data:
            _progress_bar("Job Description Match", match_data["match_score"])

        # Optional Ollama AI Coach
        if ollama_model:
            st.divider()
            st.markdown(f"### Ollama Feedback (`{ollama_model}`)")
            if st.button("Generate Personalized AI Review (Local Ollama)"):
                with st.spinner(f"Asking local {ollama_model}..."):
                    try:
                        ai_text = enhance_with_ollama(resume_text, ollama_model, job_desc)
                        st.markdown(ai_text)
                    except Exception as exc:
                        st.error(f"Ollama call failed: {exc}")

    # Job Match tab (if JD given)
    if match_data:
        with tabs[idx]:
            idx += 1
            ms = match_data["match_score"]
            st.markdown(f"### Job Description Alignment: **{ms}%**")
            st.caption(f"Semantic engine: **{match_data['semantic_backend']}**")
            if match_data.get("load_error"):
                st.info(f"Used offline TF-IDF fallback ({match_data['load_error']})")

            c1, c2, c3 = st.columns(3)
            c1.metric("Semantic Fit", f"{match_data['semantic_score']}%")
            c2.metric("Skill Overlap", f"{match_data['skill_score']}%" if match_data["skill_score"] is not None else "N/A")
            c3.metric("JD Keyword Coverage", f"{match_data['keyword_score']}%")

            mc1, mc2 = st.columns(2)
            with mc1:
                st.markdown(f"#### Matched JD Skills ({len(match_data['matched_skills'])})")
                _render_badges(match_data["matched_skills"], "badge-green", "None matched yet.")
                if match_data.get("matched_keywords"):
                    st.markdown("#### Matched JD Keywords")
                    _render_badges(match_data["matched_keywords"], "badge-blue", "-")
            with mc2:
                st.markdown(f"#### Missing JD Skills ({len(match_data['missing_skills'])})")
                _render_badges(match_data["missing_skills"], "badge-red", "You cover every detected skill!")
                if match_data.get("missing_keywords"):
                    st.markdown("#### Missing JD Terms")
                    _render_badges(match_data["missing_keywords"], "badge-yellow", "-")

    # All Problems tab
    with tabs[idx]:
        idx += 1
        errors = [i for i in issues if i["severity"] == "error"]
        warnings = [i for i in issues if i["severity"] == "warning"]
        infos = [i for i in issues if i["severity"] == "info"]

        if not issues:
            st.success("No issues found.")
        for label, bucket, fn in [
            (f"Errors ({len(errors)})", errors, st.error),
            (f"Warnings ({len(warnings)})", warnings, st.warning),
            (f"Tips ({len(infos)})", infos, st.info),
        ]:
            if bucket:
                st.markdown(f"### {label}")
                for iss in bucket:
                    body = f"**{iss['category']}:** {iss['message']}"
                    if iss.get("evidence"):
                        body += f"\n\n*Found:* `{iss['evidence']}`"
                    if iss.get("fix"):
                        body += f"\n\n**How to fix:** {iss['fix']}"
                    fn(body)

    # Bullet Rewrites tab
    with tabs[idx]:
        idx += 1
        st.markdown("### Bullet Rewrites")
        st.caption("Strong formula: **Action Verb + What You Built + Tool/Context + Measurable Result (X%, N users, Time saved)**")
        rewrites = feedback.get("bullet_rewrites", [])
        if not rewrites:
            st.success("Great job - your bullets already start with strong verbs and include numbers!")
        else:
            for rw in rewrites:
                st.markdown(
                    f'<div class="rewrite-box">'
                    f'<div style="font-size:0.8rem;color:#64748b;margin-bottom:4px;">'
                    f'<strong>Why flag it:</strong> {html.escape(rw["reason"])} &nbsp;|&nbsp; '
                    f'<strong>Try verbs:</strong> {html.escape(rw["suggested_verbs"])}</div>'
                    f'<div><strong>Before:</strong> {html.escape(rw["original"])}</div>'
                    f'<div style="margin-top:4px;color:#065f46;"><strong>Suggested:</strong> {html.escape(rw["after_template"])}</div>'
                    f'</div>',
                    unsafe_allow_html=True,
                )

        st.markdown("### All Suggestions")
        for i, tip in enumerate(feedback.get("suggestions", []), 1):
            st.markdown(f"**{i}.** {tip}")

    # Skills tab
    with tabs[idx]:
        idx += 1
        c1, c2 = st.columns(2)
        with c1:
            skills = info.get("skills", [])
            st.markdown(f"#### Technical / Domain Skills ({len(skills)})")
            _render_badges(skills, "badge-blue", "No recognized skills detected. Add a clear Technical Skills section.")
        with c2:
            soft = info.get("soft_skills", [])
            st.markdown(f"#### Soft Skills ({len(soft)})")
            _render_badges(soft, "badge-purple", "No explicit soft skills detected - show teamwork/leadership through achievements.")

        if info.get("strong_verbs_found"):
            st.markdown(f"#### Strong Action Verbs ({len(info['strong_verbs_found'])})")
            _render_badges(info["strong_verbs_found"], "badge-green", "None yet.")

    # ATS & Sections tab
    with tabs[idx]:
        idx += 1
        ac1, ac2 = st.columns(2)
        with ac1:
            st.markdown("#### ATS Checklist")
            for chk in ats_checks:
                icon = "✅" if chk["ok"] else "❌"
                color = "#065f46" if chk["ok"] else "#991b1b"
                st.markdown(f'{icon} &nbsp;<span style="color:{color};font-weight:600;">{html.escape(chk["label"])}</span>', unsafe_allow_html=True)

        with ac2:
            st.markdown("#### Sections Found")
            for name, found in info.get("sections", {}).items():
                icon = "✅" if found else "▫️"
                color = "#065f46" if found else "#64748b"
                st.markdown(f'{icon} &nbsp;<span style="color:{color};font-weight:600;">{name}</span>', unsafe_allow_html=True)

        st.divider()
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Word Count", info.get("word_count", 0))
        m2.metric("Bullets Found", info.get("bullet_count", 0))
        m3.metric("Metrics Found", info.get("metric_count", 0))
        m4.metric("Typos Flagged", len(info.get("typos", [])))

        if info.get("typos"):
            st.warning(
                "Possible typos: "
                + ", ".join(f"**{w}** → `{corr}`" for w, corr in info["typos"])
            )

    # Strengths tab
    with tabs[idx]:
        st.markdown("### Strengths")
        for pos in feedback.get("positives", []):
            st.success(pos)

    # Raw text preview
    if show_raw:
        with st.expander("Raw Extracted Text"):
            st.code(resume_text[:6000] + ("\n\n...[truncated]" if len(resume_text) > 6000 else ""), language="")

    # Downloads (TXT, HTML, JSON)
    st.divider()
    st.markdown("### Export Report")
    d1, d2, d3 = st.columns(3)
    scores_dict = {
        "overall": overall,
        "quality": quality,
        "completeness": completeness,
        "ats": ats_score,
        "job_match": match_data["match_score"] if match_data else None,
    }
    with d1:
        st.download_button(
            "Download TXT",
            data=_build_txt_report(parse_meta, info, issues, match_data, feedback, scores_dict),
            file_name="resume_report.txt",
            mime="text/plain",
            use_container_width=True,
        )
    with d2:
        st.download_button(
            "Download HTML",
            data=_build_html_report(parse_meta, info, issues, match_data, feedback, scores_dict),
            file_name="resume_report.html",
            mime="text/html",
            use_container_width=True,
        )
    with d3:
        json_payload = {
            "scores": scores_dict,
            "file": parse_meta["filename"],
            "mode": profile_tag,
            "info": {k: v for k, v in info.items() if k != "bullets"},
            "issues": issues,
            "match_data": match_data,
            "priority_actions": feedback.get("priority_actions", []),
            "bullet_rewrites": feedback.get("bullet_rewrites", []),
        }
        st.download_button(
            "Download JSON",
            data=json.dumps(json_payload, indent=2),
            file_name="resume_report.json",
            mime="application/json",
            use_container_width=True,
        )


#  UI & REPORT HELPERS

def _score_card(col, score: int, label: str, sub: str, bg: str):
    with col:
        st.markdown(
            f'<div class="score-card" style="background:{bg};">'
            f'<div class="score-num">{score}%</div>'
            f'<div class="score-label">{html.escape(label)}</div>'
            f'<div class="score-sub">{html.escape(sub)}</div>'
            f'</div>',
            unsafe_allow_html=True,
        )


def _progress_bar(label: str, value: int):
    color = "#10b981" if value >= 75 else "#f59e0b" if value >= 50 else "#ef4444"
    st.markdown(
        f'<div class="bar-row">'
        f'<div style="display:flex;justify-content:space-between;font-size:0.88rem;font-weight:600;margin-bottom:4px;">'
        f'<span>{html.escape(label)}</span><span>{value}%</span></div>'
        f'<div class="bar-track"><div class="bar-fill" style="width:{value}%;background:{color};"></div></div>'
        f'</div>',
        unsafe_allow_html=True,
    )


def _render_badges(items, css_class: str, empty_msg: str):
    if not items:
        st.caption(empty_msg)
        return
    badges = "".join(f'<span class="badge {css_class}">{html.escape(str(x))}</span>' for x in items)
    st.markdown(badges, unsafe_allow_html=True)


def _score_color(score: int) -> str:
    if score >= 75:
        return "linear-gradient(135deg,#059669,#10b981)"
    if score >= 50:
        return "linear-gradient(135deg,#d97706,#f59e0b)"
    return "linear-gradient(135deg,#dc2626,#ef4444)"


def _grade_label(score: int) -> str:
    if score >= 85:
        return "Grade: A (Strong)"
    if score >= 72:
        return "Grade: B (Good)"
    if score >= 55:
        return "Grade: C (Fair)"
    return "Grade: D (Needs work)"


def _quality_score(issues) -> int:
    score = 100
    for iss in issues:
        if iss["severity"] == "error":
            score -= 12
        elif iss["severity"] == "warning":
            score -= 5
        else:
            score -= 2
    return max(0, min(100, score))


def _overall_score(quality: int, completeness: int, ats: int, match_data) -> int:
    if match_data:
        raw = quality * 0.30 + completeness * 0.20 + ats * 0.20 + match_data["match_score"] * 0.30
    else:
        raw = quality * 0.40 + completeness * 0.32 + ats * 0.28
    return max(0, min(100, int(round(raw))))


def _build_txt_report(parse_meta, info, issues, match_data, feedback, scores) -> str:
    lines = [
        "-" * 64,
        "          RESUME CHECKER REPORT",
        "-" * 64,
        f"File          : {parse_meta.get('filename')}",
        f"Mode          : {'Student / Fresher' if info.get('is_student') else 'Experienced'}",
        f"Overall Score : {scores['overall']}%   (Quality: {scores['quality']}% | Completeness: {scores['completeness']}% | ATS: {scores['ats']}%)",
    ]
    if scores["job_match"] is not None:
        lines.append(f"Job Match     : {scores['job_match']}% ({match_data.get('semantic_backend')})")
    lines += [
        f"Word Count    : {info.get('word_count', 0)}  |  Skills: {len(info.get('skills', []))}  |  Metrics: {info.get('metric_count', 0)}",
        "",
        "--- Priority Fixes ---",
    ]
    for i, a in enumerate(feedback.get("priority_actions", []), 1):
        lines.append(f"  {i}. [{a['impact']}] {a['title']}: {a['detail']}")
    lines += ["", "--- Issues ---"]
    for iss in issues:
        tag = iss["severity"].upper().ljust(7)
        lines.append(f"  [{tag}] {iss['category']}: {iss['message']}")
        if iss.get("fix"):
            lines.append(f"            FIX: {iss['fix']}")
    if feedback.get("bullet_rewrites"):
        lines += ["", "--- Bullet Rewrites ---"]
        for rw in feedback["bullet_rewrites"]:
            lines.append(f"  BEFORE: {rw['original']}")
            lines.append(f"  BETTER: {rw['after_template']}")
            lines.append("")
    if match_data:
        lines += [
            "--- Job Match ---",
            f"  Matched Skills : {', '.join(match_data.get('matched_skills', [])) or 'None'}",
            f"  Missing Skills : {', '.join(match_data.get('missing_skills', [])) or 'None'}",
        ]
    lines += ["", "--- Strengths ---"]
    for p in feedback.get("positives", []):
        lines.append(f"  + {p}")
    lines += ["", "-" * 64, "Generated locally by Resume Checker.", "-" * 64]
    return "\n".join(lines)


def _build_html_report(parse_meta, info, issues, match_data, feedback, scores) -> str:
    esc = html.escape
    issue_rows = "".join(
        f"<li><strong>[{esc(i['severity'].upper())}] {esc(i['category'])}:</strong> {esc(i['message'])}"
        + (f"<br><em>Fix:</em> {esc(i['fix'])}" if i.get("fix") else "")
        + "</li>"
        for i in issues
    )
    rw_rows = "".join(
        f"<div class='rw'><div><b>Before:</b> {esc(r['original'])}</div>"
        f"<div class='ok'><b>Better:</b> {esc(r['after_template'])}</div></div>"
        for r in feedback.get("bullet_rewrites", [])
    )
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><title>Resume Report - {esc(parse_meta.get('filename',''))}</title>
<style>
body{{font-family:system-ui,-apple-system,Segoe UI,sans-serif;max-width:860px;margin:2rem auto;padding:0 1rem;color:#0f172a;line-height:1.5;}}
h1{{color:#4f46e5;margin-bottom:0.2rem;}}
.grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));gap:12px;margin:1.2rem 0;}}
.card{{background:#f1f5f9;border-radius:10px;padding:12px;text-align:center;}}
.num{{font-size:1.8rem;font-weight:800;color:#4f46e5;}}
.rw{{border-left:4px solid #6366f1;background:#f8fafc;padding:10px 12px;margin:8px 0;}}
.ok{{color:#065f46;margin-top:4px;}}
li{{margin-bottom:8px;}}
</style></head><body>
<h1>Resume Checker Report</h1>
<p>File: <b>{esc(parse_meta.get('filename',''))}</b> | Mode: <b>{'Student/Fresher' if info.get('is_student') else 'Experienced'}</b></p>
<div class="grid">
  <div class="card"><div class="num">{scores['overall']}%</div><div>Overall</div></div>
  <div class="card"><div class="num">{scores['quality']}%</div><div>Quality</div></div>
  <div class="card"><div class="num">{scores['completeness']}%</div><div>Completeness</div></div>
  <div class="card"><div class="num">{scores['ats']}%</div><div>ATS Ready</div></div>
  {'<div class="card"><div class="num">'+str(scores['job_match'])+'%</div><div>Job Match</div></div>' if scores['job_match'] is not None else ''}
</div>
<h2>Issues Found ({len(issues)})</h2><ul>{issue_rows or '<li>No major issues!</li>'}</ul>
<h2>Bullet Rewrite Coaching</h2>{rw_rows or '<p>Your bullets look strong!</p>'}
<h2>Strengths</h2><ul>{''.join(f'<li>{esc(p)}</li>' for p in feedback.get('positives', []))}</ul>
<hr><small>Generated locally by Resume Checker.</small>
</body></html>"""


def _show_landing():
    st.markdown("<br>", unsafe_allow_html=True)
    c1, c2, c3, c4 = st.columns(4)
    cards = [
        ("", "Wide File Support", "PDF, scanned PDF, DOCX, DOC, RTF, ODT, PPTX, HTML, MD, TXT, PNG/JPG OCR"),
        ("", "Local JD Matching", "Uses a quantized MiniLM ONNX model (~23 MB) on CPU with a TF-IDF fallback"),
        ("", "Student Friendly", "Checks Projects, CGPA, weak bullets, typos, XYZ metrics & rewrite templates"),
        ("", "Fully Offline", "Files stay on your computer. Export results as TXT, HTML, or JSON"),
    ]
    for col, (icon, title, desc) in zip((c1, c2, c3, c4), cards):
        with col:
            st.markdown(
                f'<div class="info-card" style="text-align:center;height:100%;">'
                f'<h4 style="margin:0.4rem 0;">{title}</h4>'
                f'<p style="color:#475569;font-size:0.86rem;margin:0;">{desc}</p>'
                f'</div>',
                unsafe_allow_html=True,
            )

    st.markdown("<br>", unsafe_allow_html=True)
    st.caption("Click **Load Sample Resume** above to try it without uploading a file.")


if __name__ == "__main__":
    main()
