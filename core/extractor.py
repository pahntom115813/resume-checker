"""
extractor.py - Structured information extraction from resume text.
Extracts contact details, candidate name, sections (header-aware!),
tech & soft skills (symbol-safe for C++, C#, .NET, CI/CD, Node.js),
bullets, metrics, dates, CGPA/GPA, education cues, and common typos.
"""

import re
from collections import Counter
from typing import Any, Dict, List, Set, Tuple

from core.paths import DATA_DIR


def _load_word_list(filename: str) -> List[str]:
    path = DATA_DIR / filename
    if not path.exists():
        return []
    return [
        line.strip().lower()
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.strip().startswith("#")
    ]


TECH_SKILLS_LIST: List[str] = _load_word_list("tech_skills.txt")
SOFT_SKILLS_LIST: List[str] = _load_word_list("soft_skills.txt")
STRONG_VERBS_SET: Set[str] = set(_load_word_list("action_verbs.txt"))

# Section header patterns (matched against short header-like lines!)
SECTION_HEADER_PATTERNS: Dict[str, str] = {
    "Summary":        r"(professional\s+summary|executive\s+summary|career\s+summary|summary|career\s+objective|objective|profile|about\s+me|professional\s+profile)",
    "Education":      r"(education|academic\s+background|academics|qualifications?|educational\s+qualifications?)",
    "Experience":     r"(work\s+experience|professional\s+experience|internship\s+experience|relevant\s+experience|industry\s+experience|practical\s+experience|related\s+experience|research\s+experience|experience|employment(\s+history)?|internships?|work\s+history|career\s+history)",
    "Skills":         r"(technical\s+skills|skills(\s*(&|and)\s*tools)?|core\s+competencies|competencies|technologies|tech\s+stack|areas\s+of\s+expertise|key\s+skills)",
    "Projects":       r"(academic\s+projects|personal\s+projects|technical\s+projects|software\s+projects|major\s+projects|mini\s+projects|key\s+projects|selected\s+projects|projects|portfolio)",
    "Certifications": r"(certifications?|licenses?\s*(&|and)\s*certifications?|credentials?|courses?\s*(&|and)\s*certifications?|certifications?\s*(&|and)\s*(achievements?|awards?)|trainings?|online\s+courses?)",
    "Achievements":   r"(achievements?|accomplishments?|honors?\s*(&|and)\s*awards?|awards?|recognitions?|scholarships?|certifications?\s*(&|and)\s*(achievements?|awards?))",
    "Publications":   r"(publications?|research\s+papers?|research|papers?|journals?|conferences?)",
    "Languages":      r"(languages?|linguistic\s+skills?)",
    "Volunteer":      r"(volunteer(ing)?|community\s+service|extra[\s\-]?curricular(\s+activities)?|leadership(\s*(&|and)\s*activities)?|activities|positions?\s+of\s+responsibility)",
    "Interests":      r"(interests?|hobbies)",
    "References":     r"(references?|referees?)",
}

# Regexes
EMAIL_RE = re.compile(r"[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}")
PHONE_RE = re.compile(r"(?<!\d)(\+?\d{1,3}[\s\-.]?)?(\(?\d{3,5}\)?[\s\-.]?)\d{3,5}(?:[\s\-.]?\d{3,5})?(?!\d)")
LINKEDIN_RE = re.compile(r"(https?://)?(www\.)?linkedin\.com/(in|pub)/[a-zA-Z0-9_\-]+/?", re.IGNORECASE)
GITHUB_RE = re.compile(r"(https?://)?(www\.)?github\.com/[a-zA-Z0-9_\-]+/?", re.IGNORECASE)
URL_RE = re.compile(r"(https?://[^\s,)>]+|www\.[^\s,)>]+)", re.IGNORECASE)

METRIC_RE = re.compile(
    r"(?:"
    r"[\$₹€£]\s*\d[\d,.]*\s*(?:k|m|b|lakh|lakhs|cr|crore|million|billion)?\b"
    r"|\b\d+(?:\.\d+)?\s*(?:%|percent|x\b|×|times)"
    r"|\b\d+(?:\.\d+)?\s*(?:ms|sec|secs|seconds?|mins?|minutes?|hrs?|hours?|days?|weeks?|months?|years?|gb|tb|mb|kb|fps)\b"
    r"|\b\d+\.\d+\s*s\b"
    r"|\b\d[\d,]*\+?\s*(?:users?|clients?|customers?|students?|members?|people|engineers?|developers?|employees?|analysts?|visitors?|subscribers?|followers?|learners?|projects?|apps?|requests?|queries?|records?|tickets?|transactions?|orders?|downloads?|stars?|commits?|bugs?|issues?|endpoints?|deployments?|builds?|pages?)\b"
    r"|\b(?:top|rank(?:ed)?|placed)\s*#?\s*\d+"
    r"|\b(?:increased|decreased|reduced|improved|boosted|grew|saved|cut|raised|served|processed|handled)\b[^.\n]{0,30}\d+"
    r")",
    re.IGNORECASE,
)

DATE_RE = re.compile(
    r"\b(?:jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\.?[\s,\-/']*\d{2,4}\b"
    r"|\b(?:19|20)\d{2}\s*[-–—to]+\s*(?:(?:19|20)\d{2}|present|current|ongoing|now)\b"
    r"|\b(?:0?[1-9]|1[0-2])/(?:19|20)\d{2}\b",
    re.IGNORECASE,
)

GPA_RE = re.compile(
    r"\b(?:cgpa|gpa|sgpa)\s*[:=\-]?\s*(\d(?:\.\d{1,2})?(?:\s*/\s*(?:4(?:\.0)?|5(?:\.0)?|10(?:\.0)?))?)",
    re.IGNORECASE,
)

BULLET_LINE_RE = re.compile(r"^\s*(?:[•▪▸◦‣●○◆◇►\-–—*]|\d+[.)])\s+(.+)")

# Common resume spelling mistakes: typo -> correction
COMMON_TYPOS: Dict[str, str] = {
    "teh": "the",
    "recieve": "receive",
    "recieved": "received",
    "managment": "management",
    "mangement": "management",
    "experiance": "experience",
    "expereince": "experience",
    "proffesional": "professional",
    "profesional": "professional",
    "responsable": "responsible",
    "responsibilites": "responsibilities",
    "deveoper": "developer",
    "developement": "development",
    "succesful": "successful",
    "successfull": "successful",
    "acheived": "achieved",
    "achievment": "achievement",
    "colloboration": "collaboration",
    "colaboration": "collaboration",
    "langauge": "language",
    "programing": "programming",
    "certifcation": "certification",
    "certificaton": "certification",
    "eduction": "education",
    "intership": "internship",
    "internhsip": "internship",
    "communcation": "communication",
    "communiction": "communication",
    "organzation": "organization",
    "seperate": "separate",
    "definately": "definitely",
    "occured": "occurred",
    "enviroment": "environment",
    "knowlege": "knowledge",
    "bussiness": "business",
    "impliment": "implement",
    "implimented": "implemented",
    "architech": "architect",
    "databse": "database",
    "algorithmn": "algorithm",
    "framewrok": "framework",
    "javasript": "javascript",
    "javascritp": "javascript",
    "pyhton": "python",
    "mircosoft": "microsoft",
    "microsft": "microsoft",
    "excell": "excel",
    "powerpont": "powerpoint",
    "oppurtunity": "opportunity",
    "oportunity": "opportunity",
    "referance": "reference",
    "adress": "address",
    "calender": "calendar",
    "independant": "independent",
    "maintainance": "maintenance",
    "neccessary": "necessary",
    "performace": "performance",
    "perfomance": "performance",
    "recomend": "recommend",
    "strenght": "strength",
    "succesfully": "successfully",
    "tecnical": "technical",
    "techincal": "technical",
    "universiy": "university",
    "univeristy": "university",
    "bachlor": "bachelor",
    "bacheler": "bachelor",
    "enginering": "engineering",
    "enginnering": "engineering",
    "sciene": "science",
    "analyis": "analysis",
    "optimizaton": "optimization",
    "automaton": "automation",
    "intergration": "integration",
    "documnetation": "documentation",
    "gihub": "github",
    "linkdin": "linkedin",
    "linckedIn": "linkedin",
    "sumary": "summary",
    "objectve": "objective",
    "projcet": "project",
    "skils": "skills",
}

FIRST_PERSON_RE = re.compile(r"\b(i|i'm|i've|my|me|myself|we|our|ours)\b", re.IGNORECASE)


def extract_skills_from_text(text: str, skill_list: List[str] | None = None) -> List[str]:
    """
    Symbol-safe skill matcher. Handles C++, C#, .NET, Node.js, Next.js, CI/CD, UI/UX,
    and avoids false positives on tiny tokens like 'c', 'go', or 'r'.
    """
    skills = skill_list if skill_list is not None else TECH_SKILLS_LIST
    text_lower = text.lower()
    found: List[str] = []

    for skill in skills:
        if skill == "c":
            # Case-sensitive standalone 'C' in tech contexts only
            if re.search(
                r"(?:(?<=[,/|•(\s])C(?=[,/|•)\s])(?=\s*(?:[,/|•)]|programming|language|and\b|c\+\+))|\bc\s+(?:programming|language)\b|\bc/c\+\+|\bc\s*,\s*c\+\+)",
                text,
            ):
                found.append(skill)
        elif skill == "go":
            if re.search(
                r"\b(?:golang|Go\s+(?:programming|language|developer|engineer|backend))\b|(?<=[,/|•(\s])Go(?=[,/|•)\n])",
                text,
            ):
                found.append(skill)
        else:
            pattern = r"(?<![a-zA-Z0-9])" + re.escape(skill) + r"(?![a-zA-Z0-9])"
            if re.search(pattern, text_lower):
                found.append(skill)

    # Deduplicate aliases gently (keep both if user explicitly listed, sorted cleanly)
    return sorted(set(found))


def count_skill_occurrences(text: str, skills: List[str]) -> Dict[str, int]:
    """Count occurrences of each detected skill (for keyword stuffing checks)."""
    text_lower = text.lower()
    counts: Dict[str, int] = {}
    for skill in skills:
        if len(skill) <= 2:
            continue
        pattern = r"(?<![a-zA-Z0-9])" + re.escape(skill) + r"(?![a-zA-Z0-9])"
        c = len(re.findall(pattern, text_lower))
        if c:
            counts[skill] = c
    return counts


def extract_info(text: str, mode: str = "auto") -> Dict[str, Any]:
    """
    Extract structured fields from resume text.
    mode: 'auto' | 'student' | 'experienced'
    """
    text_lower = text.lower()
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]

    email = _extract_email(text)
    phone = _extract_phone(text)
    linkedin_match = LINKEDIN_RE.search(text)
    github_match = GITHUB_RE.search(text)
    urls = URL_RE.findall(text)

    sections = _detect_sections(lines)
    tech_skills = extract_skills_from_text(text, TECH_SKILLS_LIST)
    soft_skills = extract_skills_from_text(text, SOFT_SKILLS_LIST)
    bullets = _extract_bullets(text)

    metrics = METRIC_RE.findall(text)
    dates = DATE_RE.findall(text)
    gpa_matches = GPA_RE.findall(text)
    exp_years = _extract_experience_years(text)
    is_student = _detect_is_student(text_lower, exp_years, gpa_matches, mode)

    # Action verbs analysis
    strong_verbs_counts: Dict[str, int] = {}
    for verb in STRONG_VERBS_SET:
        hits = len(re.findall(r"\b" + re.escape(verb) + r"\b", text_lower))
        if hits:
            strong_verbs_counts[verb] = hits

    # Bullets starting with strong verbs / containing metrics
    bullet_verb_starts = 0
    bullet_with_metrics = 0
    for b in bullets:
        first_word = re.findall(r"[a-zA-Z]+", b)
        if first_word and first_word[0].lower() in STRONG_VERBS_SET:
            bullet_verb_starts += 1
        if METRIC_RE.search(b):
            bullet_with_metrics += 1

    # Typos
    typos = _find_typos(text)

    # First-person pronouns inside bullet lines or body
    fp_matches = FIRST_PERSON_RE.findall("\n".join(bullets) if bullets else text)

    # Skill occurrences
    skill_counts = count_skill_occurrences(text, tech_skills)

    # Date style detection (helps detect inconsistency)
    date_styles = _detect_date_styles(text)

    info: Dict[str, Any] = {
        "name": _guess_name(lines, email),
        "email": email,
        "phone": phone,
        "linkedin_url": linkedin_match.group(0) if linkedin_match else "",
        "github_url": github_match.group(0) if github_match else "",
        "urls": urls[:10],
        "has_linkedin": bool(linkedin_match) or ("linkedin.com" in text_lower),
        "has_github": bool(github_match) or ("github.com" in text_lower),
        "has_portfolio": _has_portfolio_url(urls),
        "skills": tech_skills,
        "soft_skills": soft_skills,
        "skill_counts": skill_counts,
        "sections": sections,
        "word_count": len(text.split()),
        "line_count": len(lines),
        "bullets": bullets,
        "bullet_count": len(bullets),
        "bullet_verb_starts": bullet_verb_starts,
        "bullet_with_metrics": bullet_with_metrics,
        "strong_verbs_found": sorted(strong_verbs_counts.keys()),
        "strong_verbs_counts": strong_verbs_counts,
        "has_metrics": len(metrics) > 0,
        "metric_count": len(metrics),
        "has_dates": len(dates) > 0,
        "date_styles": date_styles,
        "gpa": gpa_matches[0] if gpa_matches else "",
        "education_mentions": len(
            re.findall(
                r"\b(bachelor|master|phd|b\.?tech|m\.?tech|b\.?e\.?|m\.?e\.?|b\.?sc|m\.?sc|bca|mca|bba|mba|b\.?com|diploma|high school|university|college|institute)\b",
                text_lower,
            )
        ),
        "has_internship": bool(re.search(r"\bintern(ship)?\b", text_lower)),
        "experience_years": exp_years,
        "is_student": is_student,
        "typos": typos,
        "first_person_count": len(fp_matches),
        "first_person_examples": [w for w, _ in Counter(m.lower() for m in fp_matches).most_common(3)],
        "completeness_score": 0,
    }

    info["completeness_score"] = _calc_completeness(info)
    return info


# Helpers

def _extract_email(text: str) -> str:
    m = EMAIL_RE.search(text)
    return m.group(0) if m else ""


def _extract_phone(text: str) -> str:
    for m in PHONE_RE.finditer(text):
        candidate = m.group(0).strip()
        digits = re.sub(r"\D", "", candidate)
        # Skip plain year ranges like 2020-2024
        if 10 <= len(digits) <= 13:
            return candidate
    return ""


def _has_portfolio_url(urls: List[str]) -> bool:
    for u in urls:
        ul = u.lower()
        if any(skip in ul for skip in ("linkedin.com", "github.com", "mailto:", "fonts.googleapis")):
            continue
        return True
    return False


def _guess_name(lines: List[str], email: str) -> str:
    """Heuristic guess for candidate name from the first 4 short lines."""
    skip_words = {
        "resume", "curriculum", "vitae", "cv", "summary", "profile",
        "objective", "education", "experience", "skills", "contact", "email",
        "phone", "mobile", "address", "linkedin", "github", "page",
    }
    for ln in lines[:5]:
        if "@" in ln or "http" in ln.lower() or "www." in ln.lower():
            continue
        if sum(ch.isdigit() for ch in ln) >= 3:
            continue
        words = re.findall(r"[A-Za-z][A-Za-z'.\-]*", ln)
        if 1 <= len(words) <= 4 and len(ln) <= 42:
            if any(w.lower() in skip_words for w in words):
                continue
            return " ".join(words)
    if email:
        local = email.split("@")[0]
        parts = re.split(r"[._\-]+", re.sub(r"\d+", "", local))
        parts = [p.capitalize() for p in parts if len(p) >= 2]
        if parts:
            return " ".join(parts[:3])
    return ""


def _detect_sections(lines: List[str]) -> Dict[str, bool]:
    """Detect sections primarily by header-like lines to prevent false positives."""
    detected = {k: False for k in SECTION_HEADER_PATTERNS}
    for ln in lines:
        cleaned = re.sub(r"^[\s\d\.\-\–\—\:\•\*\|\[\]#]+", "", ln)
        cleaned = re.sub(r"[\s:\-–—_|]+$", "", cleaned).strip()
        if not cleaned or len(cleaned) > 52 or len(cleaned.split()) > 6:
            continue
        low = cleaned.lower()
        for section, pattern in SECTION_HEADER_PATTERNS.items():
            if re.fullmatch(pattern, low):
                detected[section] = True
    # Fallback: recognize Education if degree keywords appear even without header
    full_low = "\n".join(lines).lower()
    if not detected["Education"] and re.search(
        r"\b(b\.?tech|m\.?tech|bachelor of|master of|b\.?sc|m\.?sc|bca|mca|bba|mba)\b", full_low
    ):
        detected["Education"] = True
    return detected


def _extract_bullets(text: str) -> List[str]:
    bullets: List[str] = []
    for raw_ln in text.splitlines():
        m = BULLET_LINE_RE.match(raw_ln)
        if m:
            content = m.group(1).strip()
            if len(content.split()) >= 4:
                bullets.append(content)
    return bullets


def _extract_experience_years(text: str) -> int:
    matches = re.findall(r"(\d+)\+?\s*years?\s+(?:of\s+)?(?:[\w\s]{0,20})?(?:experience|exp\b)", text, re.IGNORECASE)
    if matches:
        return max(int(x) for x in matches if int(x) < 50)
    return 0


def _detect_is_student(text_lower: str, exp_years: int, gpa_matches: List[str], mode: str) -> bool:
    if mode == "student":
        return True
    if mode == "experienced":
        return False
    if exp_years >= 2:
        return False
    student_signals = 0
    if gpa_matches:
        student_signals += 1
    if re.search(r"\b(fresher|student|undergraduate|graduating|expected\s+\d{4}|class\s+of\s+\d{4}|semester|b\.?tech|bca|b\.?e\.?|pursuing)\b", text_lower):
        student_signals += 1
    if re.search(r"\b(intern|internship|academic\s+project|college|university)\b", text_lower):
        student_signals += 1
    return student_signals >= 2 or exp_years == 0


def _find_typos(text: str) -> List[Tuple[str, str]]:
    words = set(re.findall(r"\b[a-zA-Z]{3,}\b", text))
    found: List[Tuple[str, str]] = []
    seen = set()
    for w in words:
        wl = w.lower()
        if wl in COMMON_TYPOS and wl not in seen:
            seen.add(wl)
            found.append((w, COMMON_TYPOS[wl]))
    return sorted(found, key=lambda t: t[0].lower())[:12]


def _detect_date_styles(text: str) -> List[str]:
    styles = []
    if re.search(r"\b(?:jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\.?\s+\d{4}\b", text, re.IGNORECASE):
        styles.append("Month YYYY")
    if re.search(r"\b(?:0?[1-9]|1[0-2])/\d{4}\b", text):
        styles.append("MM/YYYY")
    return styles


def _calc_completeness(info: Dict[str, Any]) -> int:
    """Student-aware completeness score (0-100)."""
    score = 0
    sections = info["sections"]
    is_student = info["is_student"]

    # Contact info (20 pts)
    if info["email"]:
        score += 10
    if info["phone"]:
        score += 5
    if info["has_linkedin"] or info["has_github"] or info["has_portfolio"]:
        score += 5

    # Core sections (50 pts)
    if sections.get("Education"):
        score += 15
    if sections.get("Skills"):
        score += 12
    if is_student:
        # For students, Projects + Experience/Internship both carry strong weight
        if sections.get("Projects"):
            score += 10
        if sections.get("Experience") or info["has_internship"]:
            score += 8
        elif sections.get("Volunteer") or sections.get("Achievements"):
            score += 4
        if sections.get("Summary"):
            score += 5
    else:
        if sections.get("Experience"):
            score += 15
        if sections.get("Summary"):
            score += 5
        if sections.get("Projects"):
            score += 3

    # Bonus sections (12 pts)
    if sections.get("Certifications"):
        score += 5
    if sections.get("Achievements"):
        score += 4
    if sections.get("Publications") or sections.get("Volunteer"):
        score += 3

    # Content depth & proof (18 pts)
    if info["metric_count"] >= 3:
        score += 10
    elif info["has_metrics"]:
        score += 5
    if info["word_count"] >= 280:
        score += 5
    if len(info["skills"]) >= 6:
        score += 3

    return min(100, score)
