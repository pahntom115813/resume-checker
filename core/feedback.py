"""
feedback.py - Student-focused coaching feedback, priority action plan,
automatic bullet-point rewrite suggestions, ATS checklist, and optional
local Ollama LLM enhancement (100% private, zero cloud APIs).
"""

import json
import re
import urllib.request
from typing import Any, Dict, List, Optional

from core.checker import WEAK_BULLET_START_RE, WEAK_PHRASE_MAP

# Smarter verb suggestions based on context words inside a bullet
_CONTEXT_VERB_HINTS = [
    (("api", "backend", "server", "database", "sql", "pipeline", "script"), "Engineered / Architected / Automated"),
    (("app", "website", "ui", "frontend", "react", "dashboard", "design"), "Built / Designed / Launched"),
    (("model", "ml", "ai", "accuracy", "dataset", "nlp", "prediction"), "Trained / Developed / Optimized"),
    (("bug", "error", "issue", "crash", "fix", "latency", "slow"), "Resolved / Reduced / Debugged"),
    (("team", "member", "student", "club", "event", "hackathon"), "Led / Coordinated / Mentored"),
    (("report", "analysis", "chart", "excel", "sales", "metric"), "Analyzed / Visualized / Presented"),
    (("test", "qa", "quality", "unit"), "Validated / Tested / Automated"),
]


def generate_feedback(
    info: Dict[str, Any],
    issues: List[Dict[str, str]],
    match_data: Optional[Dict[str, Any]] = None,
    parse_meta: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    positives = _build_positives(info, match_data, parse_meta)
    suggestions = _build_suggestions(info, issues, match_data)
    priority_actions = _build_priority_actions(issues, match_data)
    bullet_rewrites = _build_bullet_rewrites(info.get("bullets", []))
    ats_checklist = _build_ats_checklist(info, parse_meta)

    return {
        "positives": positives,
        "suggestions": suggestions,
        "priority_actions": priority_actions,
        "bullet_rewrites": bullet_rewrites,
        "ats_checklist": ats_checklist,
    }


def _build_positives(
    info: Dict[str, Any],
    match_data: Optional[Dict[str, Any]],
    parse_meta: Optional[Dict[str, Any]],
) -> List[str]:
    positives: List[str] = []
    sections = info.get("sections", {})

    if parse_meta and not parse_meta.get("used_ocr") and parse_meta.get("file_type") in {"pdf", "docx", "txt", "md"}:
        positives.append(f"Clean, selectable {parse_meta['file_type'].upper()} format — easy for ATS parsers to read.")
    if parse_meta and not parse_meta.get("has_multi_column") and not parse_meta.get("has_tables"):
        positives.append("Simple single-column layout without layout tables — ATS-friendly structure!")

    if info.get("email"):
        positives.append("Contact email detected clearly.")
    if info.get("phone"):
        positives.append("Phone number included for quick recruiter callbacks.")
    if info.get("has_linkedin"):
        positives.append("LinkedIn profile URL included.")
    if info.get("has_github"):
        positives.append("GitHub profile included — lets recruiters inspect your real projects.")
    if info.get("has_portfolio"):
        positives.append("Portfolio/personal website URL detected.")

    if sections.get("Summary"):
        positives.append("Summary/Objective section helps recruiters grasp your profile in seconds.")
    if sections.get("Projects"):
        positives.append("Projects section present — crucial for showing hands-on ability.")
    if sections.get("Certifications"):
        positives.append("Certifications section strengthens credibility.")
    if info.get("gpa"):
        positives.append(f"Academic score listed ({info['gpa']}).")

    mc = info.get("metric_count", 0)
    if mc >= 4:
        positives.append(f"Excellent quantification ({mc} numbers/metrics found) — proves real impact!")
    elif mc >= 2:
        positives.append(f"Good start on metrics ({mc} found) — aim for 4+ across your top bullets.")

    strong_count = len(info.get("strong_verbs_found", []))
    if strong_count >= 8:
        positives.append(f"Rich action verb variety ({strong_count} strong verbs detected).")

    skill_count = len(info.get("skills", []))
    if skill_count >= 12:
        positives.append(f"Strong skill breadth with {skill_count} recognized tools/skills.")
    elif skill_count >= 6:
        positives.append(f"{skill_count} recognized skills detected — solid core.")

    wc = info.get("word_count", 0)
    if 300 <= wc <= 700:
        positives.append(f"Ideal resume length ({wc} words) — crisp and scannable.")

    if info.get("typos") == []:
        positives.append("No common spelling mistakes detected.")

    if match_data:
        ms = match_data.get("match_score", 0)
        matched = match_data.get("matched_skills", [])
        if ms >= 75:
            positives.append(f"Strong job match ({ms}%) — well aligned with the target description!")
        elif ms >= 55:
            positives.append(f"Moderate-to-good job match ({ms}%) — closing a few missing skills will push it higher.")
        if matched:
            sample = ", ".join(f"`{s}`" for s in matched[:6])
            positives.append(f"Matches key job skills: {sample}{'...' if len(matched) > 6 else ''}.")

    if not positives:
        positives.append("Resume loaded successfully — follow the Priority Fixes to raise your score.")
    return positives


def _build_priority_actions(
    issues: List[Dict[str, str]],
    match_data: Optional[Dict[str, Any]],
) -> List[Dict[str, str]]:
    """Top 5 highest-impact actions ranked by severity."""
    actions: List[Dict[str, str]] = []
    for iss in issues:
        if iss["severity"] == "error":
            actions.append({
                "impact": "HIGH",
                "title": iss["category"],
                "detail": iss["fix"] or iss["message"],
            })
    if match_data and match_data.get("missing_skills"):
        miss = ", ".join(match_data["missing_skills"][:6])
        actions.append({
            "impact": "HIGH",
            "title": "Close Job Skill Gaps",
            "detail": f"Add or demonstrate these JD skills (only if you genuinely know them): {miss}.",
        })
    for iss in issues:
        if iss["severity"] == "warning" and len(actions) < 5:
            actions.append({
                "impact": "MEDIUM",
                "title": iss["category"],
                "detail": iss["fix"] or iss["message"],
            })
    return actions[:5]


def _build_suggestions(
    info: Dict[str, Any],
    issues: List[Dict[str, str]],
    match_data: Optional[Dict[str, Any]],
) -> List[str]:
    tips: List[str] = []
    for iss in issues:
        tip = iss["fix"] if iss.get("fix") else iss["message"]
        if iss["severity"] in {"error", "warning"}:
            tips.append(f"**{iss['category']}:** {tip}")
        else:
            tips.append(f"**Polish — {iss['category']}:** {tip}")

    if match_data:
        missing = match_data.get("missing_skills", [])
        if missing:
            tips.append(
                "**Missing Job Skills:** Consider weaving in (if accurate) or learning: "
                + ", ".join(f"`{s}`" for s in missing[:10])
                + "."
            )
        missing_kw = match_data.get("missing_keywords", [])
        if missing_kw:
            tips.append(
                "**Missing JD Keywords:** Check if these role terms apply to your work: "
                + ", ".join(f"`{k}`" for k in missing_kw[:8])
                + "."
            )

    if info.get("metric_count", 0) < 3:
        tips.append(
            "**Use the XYZ Formula:** Instead of `'Built a chatbot using Python'`, write "
            "`'Engineered a Python FAQ chatbot that answered 200+ student queries/week and cut email replies by 40%.'`"
        )

    # Deduplicate preserving order
    seen = set()
    unique: List[str] = []
    for t in tips:
        key = t[:70].lower()
        if key not in seen:
            seen.add(key)
            unique.append(t)
    return unique[:16]


def _build_bullet_rewrites(bullets: List[str]) -> List[Dict[str, str]]:
    """Detect weak bullets and generate tailored coaching rewrites."""
    rewrites: List[Dict[str, str]] = []
    for b in bullets:
        if len(rewrites) >= 6:
            break
        match = WEAK_BULLET_START_RE.match(b)
        has_metric = bool(re.search(r"\d", b))
        if not match and has_metric:
            continue

        b_low = b.lower()
        reason_parts = []
        if match:
            reason_parts.append(f'starts with weak phrase "{match.group(1)}"')
        if not has_metric:
            reason_parts.append("missing measurable impact/number")

        suggested_verbs = "Built / Engineered / Implemented"
        for keywords, verbs in _CONTEXT_VERB_HINTS:
            if any(k in b_low for k in keywords):
                suggested_verbs = verbs
                break

        first_verb = suggested_verbs.split("/")[0].strip()
        if match:
            remainder = b[match.end():].lstrip(" :,–-")
        else:
            remainder = b[0].lower() + b[1:] if len(b) > 1 and not b[:2].isupper() else b

        improved = f"{first_verb} {remainder.rstrip('.')}"
        if not has_metric:
            improved += ", achieving [X% faster / N users / Y% accuracy improvement]."
        else:
            improved += "."

        rewrites.append({
            "original": b,
            "reason": " & ".join(reason_parts).capitalize(),
            "suggested_verbs": suggested_verbs,
            "after_template": improved,
        })
    return rewrites


def _build_ats_checklist(
    info: Dict[str, Any],
    parse_meta: Optional[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    meta = parse_meta or {}
    return [
        {"label": "Selectable text (not scanned image)", "ok": not meta.get("used_ocr", False)},
        {"label": "Standard file format (PDF or DOCX)", "ok": meta.get("file_type", "pdf") in {"pdf", "docx"}},
        {"label": "Single-column layout", "ok": not meta.get("has_multi_column", False)},
        {"label": "No layout tables", "ok": not meta.get("has_tables", False)},
        {"label": "Contact info outside headers/footers", "ok": not meta.get("has_header_footer_text", False)},
        {"label": "Email address detected", "ok": bool(info.get("email"))},
        {"label": "Phone number detected", "ok": bool(info.get("phone"))},
        {"label": "Standard section headings (Education, Skills)", "ok": bool(info["sections"].get("Education") and info["sections"].get("Skills"))},
        {"label": "Dates included on entries", "ok": bool(info.get("has_dates"))},
        {"label": "No common spelling mistakes", "ok": len(info.get("typos", [])) == 0},
    ]


# Optional local Ollama AI Coach (zero extra disk cost, 100% private)

def get_ollama_models(timeout: float = 1.2) -> List[str]:
    """Check if local Ollama server is running and return installed model names."""
    try:
        req = urllib.request.Request("http://127.0.0.1:11434/api/tags", method="GET")
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        return [m["name"] for m in data.get("models", []) if "name" in m]
    except Exception:
        return []


def enhance_with_ollama(
    resume_text: str,
    model: str,
    job_desc: str = "",
    timeout: float = 90.0,
) -> str:
    """Ask a locally running Ollama LLM for personalized student feedback."""
    jd_block = f"\nTARGET JOB DESCRIPTION:\n{job_desc[:2000]}\n" if job_desc.strip() else ""
    prompt = (
        "You are an expert career mentor reviewing a student's resume. "
        "Be encouraging, specific, and practical. Give:\n"
        "1. Top 3 problems holding this resume back\n"
        "2. 3 rewritten stronger bullet points using real details from the resume (use [X%] placeholders where numbers are missing)\n"
        "3. One quick 15-minute fix to improve it today.\n\n"
        f"RESUME:\n{resume_text[:4000]}\n{jd_block}"
    )
    payload = json.dumps({
        "model": model,
        "prompt": prompt,
        "stream": False,
        "options": {"temperature": 0.3},
    }).encode("utf-8")
    req = urllib.request.Request(
        "http://127.0.0.1:11434/api/generate",
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    return data.get("response", "").strip()
