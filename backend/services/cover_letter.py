"""Cover letter generator. Rule based and offline; it only uses facts found in the resume.

The letter is a draft. The person edits it on the page before downloading.
"""
import io
import re

from docx import Document
from docx.shared import Inches, Pt

from backend.services.experience_checker import stated_years
from backend.services.skill_extractor import analyze_skills
from backend.services.suggestion_engine import ACTION_VERBS, METRIC_RE
from backend.utils.validators import clean_input_text

TONES = ("professional", "enthusiastic", "concise")
BULLET_START = re.compile(r"^\s*[-*\u2022\u25cf\u25aa\u2013]\s*")


def _clean(value, limit=200):
    return clean_input_text(value, limit).strip()


def _join(items):
    items = list(items)
    if len(items) <= 1:
        return "".join(items)
    return ", ".join(items[:-1]) + " and " + items[-1]


def _display(skill, resume_text):
    """Show a skill the way the resume spells it (SQL, JavaScript), not in lower case."""
    found = re.search(re.escape(skill), resume_text, re.I)
    return found.group(0) if found else skill


def achievements(resume_text, limit=2):
    """Pick resume lines that start with a past-tense action verb; lines with numbers come first."""
    scored = []
    for position, raw in enumerate(resume_text.splitlines()):
        line = BULLET_START.sub("", raw.strip())
        words = line.split()
        if len(words) < 6 or len(words) > 40:
            continue
        verb = re.sub(r"[^a-z]", "", words[0].lower())
        if verb not in ACTION_VERBS:
            continue
        sentence = "I " + line[0].lower() + line[1:]
        sentence = sentence.rstrip(" .;,") + "."
        scored.append((0 if METRIC_RE.search(line) else 1, position, sentence))
    scored.sort()
    return [s for _, _, s in scored[:limit]]


def generate_cover_letter(resume_text, job_description, name="", company="", job_title="",
                          manager="", tone="professional", why_company="", contact=""):
    name, company = _clean(name, 100), _clean(company, 100)
    job_title, manager = _clean(job_title, 100), _clean(manager, 100)
    why_company, contact = _clean(why_company, 500), _clean(contact, 200)
    tone = tone if tone in TONES else "professional"

    skills = analyze_skills(resume_text, job_description)
    matched = [_display(s, resume_text) for s in skills["matched_skills"]][:5]
    years = stated_years(resume_text)
    wins = achievements(resume_text, 1 if tone == "concise" else 2)

    role = job_title or "open position"
    at_company = f" at {company}" if company else ""
    greeting = f"Dear {manager}," if manager else "Dear Hiring Manager,"

    # opening
    background = ""
    if years and matched:
        background = f" With {years} years of experience in {_join(matched[:3])}, I can contribute from the start."
    elif matched:
        background = f" My background in {_join(matched[:3])} fits what the role needs."
    if tone == "enthusiastic":
        opening = f"I was excited to see the {role} opening{at_company}, and I would love to be considered.{background}"
    elif tone == "concise":
        opening = f"I am applying for the {role} position{at_company}.{background}"
    else:
        opening = f"I am writing to apply for the {role} position{at_company}.{background}"

    paragraphs = [opening]

    # evidence
    body = []
    if matched:
        body.append(f"The role calls for {_join(matched)}, and I have used these in my work.")
    body.extend(wins)
    if body:
        paragraphs.append(" ".join(body))

    # why this company (only what the person wrote, or a plain neutral line)
    if why_company:
        paragraphs.append(why_company if why_company.endswith((".", "!", "?")) else why_company + ".")
    elif company and tone != "concise":
        paragraphs.append(f"I would be glad to bring this experience to the team at {company}.")

    # closing
    if tone == "concise":
        closing = "Thank you for your time. I would welcome a conversation."
    elif tone == "enthusiastic":
        closing = ("Thank you for reading my application. I would love to talk about how I can help, "
                   "and I look forward to hearing from you.")
    else:
        closing = ("Thank you for considering my application. I would welcome the opportunity to discuss "
                   "how my experience fits your needs.")
    paragraphs.append(closing)

    signoff = "Sincerely,\n" + (name or "[Your name]")
    if contact:
        signoff += "\n" + contact
    return greeting + "\n\n" + "\n\n".join(paragraphs) + "\n\n" + signoff


def build_cover_letter_docx(text):
    doc = Document()
    for section in doc.sections:
        section.left_margin = section.right_margin = Inches(1)
        section.top_margin = section.bottom_margin = Inches(1)
    normal = doc.styles["Normal"]
    normal.font.name = "Calibri"
    normal.font.size = Pt(11)

    for block in text.strip().split("\n\n"):
        p = doc.add_paragraph()
        p.paragraph_format.space_after = Pt(10)
        lines = block.split("\n")
        for i, line in enumerate(lines):
            run = p.add_run(line)
            if i < len(lines) - 1:
                run.add_break()

    buffer = io.BytesIO()
    doc.save(buffer)
    buffer.seek(0)
    return buffer
