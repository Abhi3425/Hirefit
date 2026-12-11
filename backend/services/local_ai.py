"""Built-in offline "AI" review: no API key, no download, no internet.

It combines the analysis results with a skill-relationship model (semantic partial credit),
role prediction, and rule-based bullet rewriting. It is NOT a generative LLM - it never
invents facts; everything it says is derived from your resume and the job description.
"""
import math
import re

from backend.services.skill_extractor import extract_skills
from backend.services.skill_categories import CATEGORIES

# Skills that are close enough that experience in one is transferable to the other.
RELATED_GROUPS = [
    {"tensorflow", "keras", "pytorch", "scikit-learn", "deep learning", "machine learning"},
    {"mysql", "postgresql", "oracle", "sqlite", "sql"},
    {"aws", "azure", "gcp", "google cloud"},
    {"react", "angular", "vue", "next.js", "javascript", "typescript"},
    {"django", "flask", "fastapi", "express", "node.js"},
    {"power bi", "tableau", "excel", "data visualization"},
    {"docker", "kubernetes", "ci/cd", "jenkins", "gitlab"},
    {"spark", "hadoop", "kafka", "etl", "airflow"},
    {"nlp", "natural language processing", "llm", "langchain", "generative ai"},
    {"java", "spring boot", "kotlin"},
    {"mongodb", "redis", "bigquery", "snowflake"},
]

# Role profiles: skill -> weight. Used for a simple weighted role-fit classifier.
ROLES = {
    "Data Analyst": {"sql": 3, "excel": 2, "power bi": 3, "tableau": 3, "pandas": 2, "data analysis": 3, "data visualization": 2, "statistics": 2, "python": 1},
    "Machine Learning Engineer": {"machine learning": 3, "deep learning": 3, "python": 2, "scikit-learn": 2, "tensorflow": 2, "pytorch": 2, "nlp": 2, "pandas": 1, "numpy": 1, "feature engineering": 2},
    "Data Engineer": {"sql": 2, "spark": 3, "kafka": 3, "airflow": 3, "etl": 3, "aws": 2, "python": 2, "hadoop": 2, "data warehousing": 2},
    "Full-Stack Developer": {"javascript": 2, "react": 3, "node.js": 3, "html": 1, "css": 1, "sql": 1, "mongodb": 2, "express": 2, "rest api": 2, "typescript": 2},
    "Backend Developer": {"python": 2, "java": 2, "flask": 2, "django": 2, "spring boot": 3, "rest api": 3, "sql": 2, "postgresql": 2, "docker": 1, "microservices": 2},
    "DevOps / Cloud Engineer": {"aws": 3, "azure": 3, "docker": 3, "kubernetes": 3, "ci/cd": 3, "jenkins": 2, "linux": 2, "git": 1},
    "SAP Consultant": {"sap": 3, "sap abap": 3, "sap hana": 3},
}

WEAK_STARTS = [
    (r"^(responsible for|in charge of)\s+", "Managed "),
    (r"^(worked on|worked with)\s+", "Developed "),
    (r"^(helped (with|to)?|assisted (with|in)?)\s+", "Supported "),
    (r"^(involved in|participated in)\s+", "Contributed to "),
    (r"^(did|made)\s+", "Delivered "),
    (r"^(was|were)\s+(responsible for)\s+", "Owned "),
]


def predict_roles(skills, top_n=3):
    scored = []
    for role, weights in ROLES.items():
        total = sum(weights.values())
        hit = sum(w for s, w in weights.items() if s in skills)
        scored.append((role, round(100 * hit / total, 1)))
    scored = [r for r in sorted(scored, key=lambda r: -r[1]) if r[1] > 0]
    return scored[:top_n]


def related_credit(resume_skills, missing_skills):
    """For each missing skill, return a resume skill that is closely related (transferable)."""
    out = []
    for m in missing_skills:
        for group in RELATED_GROUPS:
            if m in group:
                have = sorted((group & set(resume_skills)) - {m})
                if have:
                    out.append((m, have[0]))
                    break
    return out


def semantic_skill_score(resume_skills, job_skills):
    """Skill match where a closely related skill earns 50% credit."""
    if not job_skills:
        return 0.0
    rs, total = set(resume_skills), 0.0
    for js in job_skills:
        if js in rs:
            total += 1
        elif any(js in g and (g & rs) for g in RELATED_GROUPS):
            total += 0.5
    return round(100 * total / len(job_skills), 2)


def rewrite_bullets(resume_text, limit=4):
    results = []
    for raw in resume_text.splitlines():
        line = raw.strip(" \t-•*▪●")
        if len(line) < 25:
            continue
        for pattern, replacement in WEAK_STARTS:
            m = re.match(pattern, line, re.I)
            if m:
                rest = line[m.end():].rstrip(".")
                improved = f"{replacement}{rest}"
                if not re.search(r"\d", improved):
                    improved += " - add a measurable result (e.g. time saved, users served, % improved)"
                results.append({"original": line[:300], "improved": improved[:400]})
                break
        if len(results) >= limit:
            break
    return results


def _fmt(items, n=5):
    items = list(items)[:n]
    return ", ".join(items[:-1]) + (" and " if len(items) > 1 else "") + items[-1] if items else ""


def _questions(matched, missing):
    qs = [f"Tell me about a project where you used {s}. What was your role and the outcome?" for s in matched[:3]]
    qs += [f"You haven't listed {s} - how would you get productive with it quickly?" for s in missing[:2]]
    return qs[:5] or ["Walk me through your strongest project and the decisions you made."]


def local_review(resume_text, job_description, analysis, quality):
    resume_skills = analysis.get("resume_skills") or extract_skills(resume_text)
    job_skills = analysis.get("job_skills") or extract_skills(job_description)
    matched = analysis.get("matched_skills", [])
    missing = analysis.get("missing_skills", [])
    sem = semantic_skill_score(resume_skills, job_skills)
    roles = predict_roles(set(resume_skills))
    transfer = related_credit(resume_skills, missing)

    score = analysis.get("skill_match_score", 0)
    fit = "strong" if score >= 70 else "moderate" if score >= 40 else "limited"
    summary = (f"Skill overlap with this job is {fit} ({score:.0f}% exact, {sem:.0f}% when closely related skills "
               f"are counted).")
    if roles:
        summary += f" Your skills look closest to a {roles[0][0]} profile ({roles[0][1]:.0f}% role fit)."

    strengths = []
    if matched:
        strengths.append(f"Matches the job on {_fmt(matched, 6)}.")
    if len(quality.get("action_verbs", [])) >= 4:
        strengths.append("Uses strong action verbs in your experience descriptions.")
    if quality.get("metrics_found", 0) >= 2:
        strengths.append("Includes measurable results, which recruiters look for.")
    if all(quality.get("sections", {}).get(s) for s in ("experience", "education", "skills")):
        strengths.append("Has clearly labelled core sections that ATS software can parse.")

    improvements = []
    for need, have in transfer[:3]:
        improvements.append(f"The job wants {need}; you list {have}. Mention how that experience transfers.")
    still_missing = [m for m in missing if m not in {t[0] for t in transfer}]
    if still_missing:
        improvements.append(f"Add genuine experience with {_fmt(still_missing, 5)} (courses or a small project count).")
    improvements += [r for r in analysis.get("recommendations", [])[2:6] if r not in improvements]
    improvements = improvements[:6]

    tailored = ""
    if resume_skills:
        top = [s for s in matched if s in resume_skills][:5] or resume_skills[:5]
        role = roles[0][0] if roles else "technology professional"
        tailored = (f"{role} with hands-on experience in {_fmt(top)}. "
                    f"Seeking to apply these skills to this role. "
                    f"[Add one sentence with your strongest measurable achievement.]")

    return {
        "summary": summary,
        "strengths": strengths[:4] or ["Your resume was parsed successfully; add more detail to surface strengths."],
        "improvements": improvements or ["No major gaps detected for this job description."],
        "rewritten_bullets": rewrite_bullets(resume_text),
        "tailored_summary": tailored,
        "interview_questions": _questions(matched, missing),
        "semantic_match_score": sem,
        "role_fit": [{"role": r, "fit": f} for r, f in roles],
    }
