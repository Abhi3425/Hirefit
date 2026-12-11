"""Resume quality checks (ATS-style) and actionable suggestions."""
import re

from backend.services.text_preprocessor import word_count

SECTION_PATTERNS = {
    "summary": r"\b(summary|objective|profile|professional|about me)\b",
    "experience": r"\b(experience|employment|work history|internship)s?\b",
    "education": r"\b(education|academic|qualification)s?\b",
    "skills": r"\b(skills|technical skills|technologies|tools)\b",
    "projects": r"\b(projects?|portfolio)\b",
    "certifications": r"\b(certifications?|courses|licenses?)\b",
}

ACTION_VERBS = {
    "built", "developed", "designed", "implemented", "created", "led", "managed", "improved",
    "optimized", "reduced", "increased", "automated", "analyzed", "deployed", "delivered",
    "launched", "engineered", "architected", "integrated", "migrated", "trained", "collaborated",
    "streamlined", "achieved", "established", "mentored", "resolved", "tested", "maintained",
}

EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
PHONE_RE = re.compile(r"(\+?\d[\d\s().-]{8,}\d)")
LINK_RE = re.compile(r"(linkedin\.com|github\.com)", re.I)
METRIC_RE = re.compile(r"\d+(\.\d+)?\s?(%|x\b|k\b|m\b|\+)|[$₹€]\s?\d|\b\d{2,}\s(users|clients|requests|records|customers)", re.I)


def detect_sections(text):
    lines = [l.strip().lower() for l in text.splitlines() if 0 < len(l.strip()) <= 40]
    found = {}
    for name, pattern in SECTION_PATTERNS.items():
        found[name] = any(re.search(pattern, l) for l in lines)
    return found


def analyze_quality(resume_text):
    sections = detect_sections(resume_text)
    words = word_count(resume_text)
    lowered = resume_text.lower()
    verbs_used = sorted({v for v in ACTION_VERBS if re.search(rf"\b{v}\b", lowered)})
    metrics = len(METRIC_RE.findall(resume_text))
    contact = {
        "email": bool(EMAIL_RE.search(resume_text)),
        "phone": bool(PHONE_RE.search(resume_text)),
        "links": bool(LINK_RE.search(resume_text)),
    }

    points = (
        (6 if contact["email"] else 0) + (4 if contact["phone"] else 0) + (4 if contact["links"] else 0)
        + 6 * sum(sections[s] for s in ("experience", "education", "skills"))
        + 3 * sum(sections[s] for s in ("summary", "projects", "certifications"))
        + min(len(verbs_used), 8) * 2
        + min(metrics, 5) * 3
        + (15 if 300 <= words <= 900 else 8 if 150 <= words < 300 or 900 < words <= 1400 else 0)
    )
    return {
        "ats_score": min(points, 100),
        "sections": sections,
        "contact": contact,
        "word_count": words,
        "action_verbs": verbs_used,
        "metrics_found": metrics,
    }


def build_suggestions(quality, skill_score, missing_skills, missing_keywords):
    s = []
    if skill_score < 40:
        s.append("Low skill match: tailor the resume to this job and add the required skills you genuinely have.")
    elif skill_score < 70:
        s.append("Moderate skill match: highlight relevant projects and technologies closer to the top of the resume.")
    else:
        s.append("Strong skill match: keep the resume focused on this role's requirements.")
    if missing_skills:
        s.append("Skills in the job description but not in your resume: " + ", ".join(missing_skills[:10]) + ". Add them only if you have real experience.")
    else:
        s.append("No major skills from the job description are missing.")
    if missing_keywords:
        s.append("Important job-description terms to work in naturally: " + ", ".join(missing_keywords[:8]) + ".")
    for section in ("summary", "experience", "education", "skills", "projects"):
        if not quality["sections"].get(section):
            s.append(f"Add a clearly labelled '{section.title()}' section so ATS parsers can find it.")
    c = quality["contact"]
    if not c["email"]:
        s.append("No email address detected - add one in the header.")
    if not c["phone"]:
        s.append("No phone number detected - add one in the header.")
    if not c["links"]:
        s.append("Add your LinkedIn and/or GitHub URL.")
    if len(quality["action_verbs"]) < 4:
        s.append("Start bullet points with strong action verbs (built, optimized, deployed, led...).")
    if quality["metrics_found"] < 2:
        s.append("Quantify achievements (e.g. 'reduced load time by 30%', 'served 5k users').")
    wc = quality["word_count"]
    if wc < 250:
        s.append("Resume looks short - expand on projects, responsibilities and results.")
    elif wc > 1100:
        s.append("Resume is long - aim for 1-2 pages and cut older or irrelevant details.")
    return s
