"""
checker.py - Deep rule-based quality & ATS checker (25+ student-friendly checks).
Each issue includes: severity, category, message, fix, and evidence.
"""

import re
from typing import Any, Dict, List, Optional

# Weak/passive phrases -> suggested strong alternatives
WEAK_PHRASE_MAP: Dict[str, str] = {
    "responsible for": "Led / Owned / Managed",
    "duties included": "Delivered / Executed / Handled",
    "worked on": "Built / Engineered / Developed",
    "helped with": "Collaborated on / Accelerated / Supported",
    "assisted in": "Contributed to / Streamlined / Executed",
    "involved in": "Designed / Implemented / Coordinated",
    "participated in": "Contributed to / Presented at / Co-led",
    "tasked with": "Spearheaded / Completed / Delivered",
    "was in charge of": "Directed / Oversaw / Managed",
    "worked closely with": "Partnered with / Collaborated with",
    "tried to": "Delivered / Achieved",
    "got": "Earned / Secured / Achieved",
    "did ": "Executed / Conducted / Completed",
    "made ": "Created / Built / Designed",
}

WEAK_BULLET_START_RE = re.compile(
    r"^(responsible for|duties included|worked on|worked with|helped(?: with| to)?|"
    r"assisted(?: in| with)?|involved in|participated in|tasked with|"
    r"was in charge of|made|did|got|used|learned|familiar with|knowledge of)\b",
    re.IGNORECASE,
)

CLICHES = [
    "team player", "detail-oriented", "detail oriented", "self-starter",
    "go-getter", "results-driven", "results driven", "hard worker",
    "hardworking", "dynamic", "synergy", "guru", "rockstar", "ninja",
    "wizard", "thought leader", "passionate about", "fast learner",
    "quick learner", "outside the box", "wear many hats", "people person",
    "perfectionist", "highly motivated",
]

UNPROFESSIONAL_EMAIL_WORDS = [
    "cool", "boy", "girl", "cutie", "baby", "sweet", "sexy", "hot",
    "gamer", "pro", "king", "queen", "boss", "hacker", "noob", "swag",
    "devil", "angel", "ninja", "crazy", "funny", "lol", "xxx", "69", "420",
]

ATS_BAD_PATTERNS = [
    (r"<(?:div|span|table|tr|td|img|script|style)[^>]*>", "HTML tags detected in resume text", "Remove raw HTML markup and export cleanly from Word, Google Docs, or LaTeX."),
    (r"[│┃║╔╗╚╝╠╣╦╩╬]{2,}", "ASCII table/box-drawing characters detected", "Remove tables and border boxes — ATS parsers scramble columns inside them."),
    (r"[■□●○◆◇★☆]{4,}", "Heavy decorative symbols detected", "Use standard bullet characters (• or -) instead of decorative icons or star ratings."),
]


def check_resume_quality(
    text: str,
    info: Dict[str, Any],
    parse_meta: Optional[Dict[str, Any]] = None,
) -> List[Dict[str, str]]:
    """Run all quality, formatting, student-readiness, and ATS checks."""
    issues: List[Dict[str, str]] = []
    text_lower = text.lower()
    is_student = bool(info.get("is_student", True))
    is_tech = _is_tech_resume(info, text_lower)

    # 1. File / ATS parsing metadata checks
    if parse_meta:
        ftype = parse_meta.get("file_type", "").lower()
        if parse_meta.get("used_ocr"):
            issues.append(_issue(
                "error", "ATS Compatibility",
                "Resume was parsed using OCR (image-based or scanned file).",
                "Re-export as a selectable text PDF or DOCX from Word/Google Docs/Overleaf. Most ATS bots cannot read scanned images.",
                f"File: {parse_meta.get('filename', '')}",
            ))
        elif ftype in {"png", "jpg", "jpeg", "webp", "bmp", "tif", "tiff", "pptx", "doc"}:
            issues.append(_issue(
                "warning", "File Format",
                f"'.{ftype}' is not ideal for online job applications.",
                "Convert your final resume to a clean text-based .pdf or .docx before submitting to employers.",
                f"Uploaded as .{ftype}",
            ))

        if parse_meta.get("has_multi_column"):
            issues.append(_issue(
                "warning", "ATS Compatibility",
                "Multi-column layout detected in your PDF.",
                "Single-column resumes parse far more reliably across ATS software (Workday, Taleo, Greenhouse).",
            ))

        if parse_meta.get("has_tables"):
            issues.append(_issue(
                "warning", "ATS Compatibility",
                "Tables detected inside your document.",
                "Replace layout tables with standard headings and tab stops; ATS parsers sometimes drop or jumble table cells.",
            ))

        if parse_meta.get("has_header_footer_text"):
            issues.append(_issue(
                "info", "ATS Compatibility",
                "Text found inside document header/footer.",
                "Put your name, email, phone, and links in the main body top section — some ATS parsers ignore headers/footers.",
            ))

        pages = parse_meta.get("page_count", 1)
        if is_student and pages > 1:
            issues.append(_issue(
                "warning", "Length & Pages",
                f"Resume appears to span {pages} pages — students/freshers should keep it to 1 page.",
                "Trim older school details, wordy descriptions, and filler lines to fit tightly on 1 clean page.",
                f"{pages} pages detected",
            ))
        elif not is_student and pages > 2:
            issues.append(_issue(
                "warning", "Length & Pages",
                f"Resume spans {pages} pages — aim for 1–2 pages.",
                "Condense roles older than 10 years and focus on recent, relevant achievements.",
                f"{pages} pages detected",
            ))

    # 2. Contact info checks
    email = info.get("email", "")
    if not email:
        issues.append(_issue(
            "error", "Contact Info",
            "No email address found.",
            "Place a clear, clickable email address right under your name at the top of the resume.",
        ))
    else:
        local = email.split("@")[0].lower()
        digits = re.findall(r"\d", local)
        bad_word = next((w for w in UNPROFESSIONAL_EMAIL_WORDS if w in local), None)
        if bad_word or len(digits) >= 5:
            issues.append(_issue(
                "info", "Contact Info",
                f"Email address '{email}' may look slightly informal to recruiters.",
                "Use a simple professional format like firstname.lastname@gmail.com.",
                email,
            ))

    if not info.get("phone"):
        issues.append(_issue(
            "warning", "Contact Info",
            "No phone number found.",
            "Add your phone number with country code (e.g., +91 98765 43210) so HR can reach you.",
        ))

    if not info.get("has_linkedin"):
        issues.append(_issue(
            "warning", "Online Presence",
            "No LinkedIn profile link found.",
            "Create or polish your LinkedIn profile and add a custom URL (linkedin.com/in/yourname).",
        ))

    if not info.get("has_github") and not info.get("has_portfolio") and is_tech:
        issues.append(_issue(
            "warning", "Online Presence",
            "No GitHub or portfolio link found for a tech-oriented resume.",
            "Add your GitHub (github.com/yourname) with 2–3 well-documented projects and README files.",
        ))

    # 3. Content length checks
    wc = info.get("word_count", 0)
    if wc < 150:
        issues.append(_issue(
            "error", "Content Length",
            f"Resume is far too short ({wc} words).",
            "Aim for 300–650 words by adding concrete project descriptions, tech stacks, coursework, and outcomes.",
            f"{wc} words",
        ))
    elif wc < 280:
        issues.append(_issue(
            "warning", "Content Length",
            f"Resume is slightly thin ({wc} words).",
            "Expand your top 2–3 projects/experiences with 2–3 impact-focused bullet points each.",
            f"{wc} words",
        ))
    elif is_student and wc > 750:
        issues.append(_issue(
            "warning", "Content Length",
            f"Resume is quite long for a student/fresher ({wc} words).",
            "Recruiters spend ~6–10 seconds scanning. Cut fluff and target 350–650 focused words.",
            f"{wc} words",
        ))
    elif wc > 1100:
        issues.append(_issue(
            "warning", "Content Length",
            f"Resume is very long ({wc} words).",
            "Tighten bullet points to 1–2 lines each and remove less relevant details.",
            f"{wc} words",
        ))

    # 4. Section completeness checks
    sections = info.get("sections", {})
    if not sections.get("Education"):
        issues.append(_issue(
            "error", "Missing Section",
            "Education section not detected.",
            "Add an 'Education' heading with your degree, college/university, graduation year, and CGPA (if strong).",
        ))
    elif is_student and not info.get("gpa"):
        issues.append(_issue(
            "info", "Education",
            "No GPA/CGPA mentioned.",
            "If your CGPA is 7.0/10 (or 3.0/4.0) or higher, listing it helps campus recruiters filter quickly.",
        ))

    if not sections.get("Skills"):
        issues.append(_issue(
            "error", "Missing Section",
            "Skills section not detected.",
            "Add a dedicated 'Technical Skills' section grouped into categories (Languages, Frameworks, Tools, Databases).",
        ))

    if is_student:
        if not sections.get("Projects"):
            issues.append(_issue(
                "error", "Missing Section",
                "No Projects section found — this is the #1 section recruiters check on student resumes!",
                "Add 2–4 real projects with title, tech stack, GitHub link, problem solved, and measurable results.",
            ))
        if not sections.get("Experience") and not info.get("has_internship"):
            issues.append(_issue(
                "info", "Experience",
                "No internship or work experience section detected.",
                "That's totally okay as a student! Compensate with strong projects, hackathons, open-source PRs, or club roles.",
            ))
    else:
        if not sections.get("Experience"):
            issues.append(_issue(
                "error", "Missing Section",
                "Experience section not detected.",
                "Add a reverse-chronological 'Experience' section with job title, company, dates, and impact bullets.",
            ))

    if not sections.get("Summary"):
        issues.append(_issue(
            "warning", "Missing Section",
            "No Summary or Objective section found.",
            "Add a crisp 2-line Summary naming your target role, top 3 skills, and 1 standout achievement.",
        ))

    if not sections.get("Certifications") and not sections.get("Achievements"):
        issues.append(_issue(
            "info", "Bonus Sections",
            "No Certifications or Achievements section found.",
            "Consider adding relevant certifications, hackathon wins, coding contest ratings, or scholarships.",
        ))

    # 5. Weak phrases & bullet openers
    weak_found = []
    for phrase in WEAK_PHRASE_MAP:
        if phrase in text_lower:
            weak_found.append(phrase.strip())
    if weak_found:
        examples = ", ".join(f'"{w}"' for w in weak_found[:4])
        issues.append(_issue(
            "warning", "Weak Language",
            f"Passive/weak phrasing found: {examples}.",
            "Start bullets with strong ownership verbs like 'Built', 'Engineered', 'Reduced', 'Automated', or 'Led'.",
            examples,
        ))

    bullets = info.get("bullets", [])
    weak_bullets = [b for b in bullets if WEAK_BULLET_START_RE.match(b)]
    if weak_bullets:
        issues.append(_issue(
            "warning", "Bullet Quality",
            f"{len(weak_bullets)} bullet point(s) start with a weak verb or phrase.",
            "Check the 'Suggested Rewrites' section in the Suggestions tab for stronger phrasing.",
            weak_bullets[0][:100],
        ))

    if len(bullets) == 0 and wc >= 180:
        issues.append(_issue(
            "warning", "Readability",
            "No bullet points detected — your resume may look like dense paragraphs.",
            "Break project and experience details into concise 1–2 line bullet points starting with action verbs.",
        ))

    long_bullets = [b for b in bullets if len(b.split()) > 32]
    if long_bullets:
        issues.append(_issue(
            "info", "Readability",
            f"{len(long_bullets)} bullet point(s) are quite long (32+ words).",
            "Keep bullets punchy (12–25 words each) so recruiters can scan key metrics immediately.",
            long_bullets[0][:100] + "...",
        ))

    # 6. Action verbs strength & variety
    strong_counts: Dict[str, int] = info.get("strong_verbs_counts", {})
    strong_total = len(strong_counts)
    if strong_total < 4:
        issues.append(_issue(
            "warning", "Action Verbs",
            f"Only {strong_total} strong action verb(s) detected.",
            "Use varied power verbs: Designed, Implemented, Optimized, Automated, Analyzed, Launched, Resolved.",
            ", ".join(sorted(strong_counts.keys())) or "None detected",
        ))
    overused_verbs = [f"{v} ({c}×)" for v, c in strong_counts.items() if c >= 4]
    if overused_verbs:
        issues.append(_issue(
            "info", "Action Verbs",
            f"Some verbs are repeated heavily: {', '.join(overused_verbs[:4])}.",
            "Swap repeats with fresh synonyms (e.g., Built → Architected / Engineered / Launched).",
            ", ".join(overused_verbs[:4]),
        ))

    # 7. Quantified impact / metrics
    metric_count = info.get("metric_count", 0)
    if metric_count == 0:
        issues.append(_issue(
            "error" if not is_student else "warning",
            "Quantified Impact",
            "No numbers or measurable metrics found anywhere in your resume!",
            "Use the Google XYZ formula: 'Accomplished [X] as measured by [Y], by doing [Z]' (e.g., 'Reduced API latency by 35% using Redis caching').",
        ))
    elif metric_count < 3:
        issues.append(_issue(
            "info", "Quantified Impact",
            f"Only {metric_count} measurable metric(s) found.",
            "Try to add numbers to at least 3–5 bullets: % improvement, users served, dataset size, latency, revenue, or team size.",
        ))

    # 8. First-person pronouns
    fp_count = info.get("first_person_count", 0)
    if fp_count >= 2:
        fp_ex = ", ".join(f'"{w}"' for w in info.get("first_person_examples", []))
        issues.append(_issue(
            "warning", "Writing Tone",
            f"First-person pronouns used ({fp_count}×): {fp_ex}.",
            "Resumes should drop 'I', 'my', and 'we' — write 'Built a REST API' instead of 'I built a REST API'.",
            fp_ex,
        ))

    # 9. Clichés
    cliches_found = [c for c in CLICHES if re.search(r"(?<![a-zA-Z])" + re.escape(c) + r"(?![a-zA-Z])", text_lower)]
    if cliches_found:
        examples = ", ".join(f'"{c}"' for c in cliches_found[:4])
        issues.append(_issue(
            "info", "Overused Buzzwords",
            f"Cliché phrases detected: {examples}.",
            "Replace generic adjectives with proof — instead of 'team player', describe collaborating with 4 teammates to ship on time.",
            examples,
        ))

    # 10. Typos
    typos = info.get("typos", [])
    if typos:
        pairs = ", ".join(f'"{w}" → "{corr}"' for w, corr in typos[:5])
        issues.append(_issue(
            "error" if len(typos) >= 3 else "warning",
            "Spelling & Typos",
            f"Possible spelling mistake(s) detected: {pairs}.",
            "Proofread carefully or run spell-check — typos are one of the fastest reasons resumes get rejected.",
            pairs,
        ))

    # 11. Dates & formatting consistency
    if not info.get("has_dates") and (sections.get("Experience") or sections.get("Education")):
        issues.append(_issue(
            "warning", "Dates",
            "No dates found for your Education or Experience entries.",
            "Always include month & year ranges (e.g., 'Jun 2024 – Aug 2024' or '2022 – 2026').",
        ))
    elif len(info.get("date_styles", [])) > 1:
        styles = " and ".join(info["date_styles"])
        issues.append(_issue(
            "info", "Formatting Consistency",
            f"Mixed date formats detected ({styles}).",
            "Pick one format (recommended: 'Mon YYYY', e.g., 'May 2025') and use it everywhere.",
            styles,
        ))

    # 12. Inline ATS patterns
    for pattern, msg, fix in ATS_BAD_PATTERNS:
        if re.search(pattern, text):
            issues.append(_issue("warning", "ATS Compatibility", msg, fix))

    # 13. Skills depth & keyword stuffing check
    skill_count = len(info.get("skills", []))
    if skill_count < 4:
        issues.append(_issue(
            "warning", "Skills",
            f"Only {skill_count} recognized technical/domain skill(s) detected.",
            "List the specific languages, frameworks, software, and tools you have actually used in projects or coursework.",
            f"{skill_count} found",
        ))

    stuffed = [f"{k} ({v}×)" for k, v in info.get("skill_counts", {}).items() if v >= 8]
    if stuffed:
        issues.append(_issue(
            "info", "Keyword Stuffing Risk",
            f"Some keywords appear unusually often: {', '.join(stuffed[:3])}.",
            "Mention each skill naturally where you used it instead of repeating it excessively.",
            ", ".join(stuffed[:3]),
        ))

    # Sort errors first, then warnings, then info
    order = {"error": 0, "warning": 1, "info": 2}
    issues.sort(key=lambda x: order.get(x["severity"], 3))
    return issues


def _issue(severity: str, category: str, message: str, fix: str = "", evidence: str = "") -> Dict[str, str]:
    return {
        "severity": severity,
        "category": category,
        "message": message,
        "fix": fix,
        "evidence": evidence,
    }


def _is_tech_resume(info: Dict[str, Any], text_lower: str) -> bool:
    tech_cues = {
        "software", "developer", "engineer", "programming", "computer science",
        "backend", "frontend", "fullstack", "full-stack", "data science",
        "machine learning", "web development", "devops", "cybersecurity",
        "cloud", "ai/ml", "b.tech", "btech", "bca", "mca",
    }
    if any(cue in text_lower for cue in tech_cues):
        return True
    dev_skills = {
        "python", "java", "javascript", "typescript", "c++", "c#", "react",
        "node.js", "nodejs", "django", "flask", "fastapi", "docker", "aws",
        "tensorflow", "pytorch", "git", "github", "sql",
    }
    return len(set(info.get("skills", [])) & dev_skills) >= 2
