"""Build a DOCX from the structured data of the resume builder page."""
import io
import re

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Inches, Pt, RGBColor

from backend.utils.validators import clean_input_text

TEMPLATES = ("classic", "modern", "compact", "executive", "minimal", "banner", "elegant")
CENTERED = ("classic", "elegant")
FONTS = {"classic": "Georgia", "executive": "Cambria", "elegant": "Georgia"}   # others: Calibri
ACCENT_NAME = ("modern", "banner", "elegant", "executive")
MAX_ITEMS = 20


def _text(value, limit=2000):
    return clean_input_text(value, limit).strip()


def _items(value, fields):
    """Keep at most MAX_ITEMS dict entries, with only the expected text fields."""
    if not isinstance(value, list):
        return []
    cleaned = []
    for entry in value[:MAX_ITEMS]:
        if isinstance(entry, dict):
            row = {field: _text(entry.get(field)) for field in fields}
            if any(row.values()):
                cleaned.append(row)
    return cleaned


def clean_resume_data(data):
    data = data if isinstance(data, dict) else {}
    personal = data.get("personal") if isinstance(data.get("personal"), dict) else {}
    accent = _text(data.get("accent"), 7)
    template = _text(data.get("template"), 20)
    return {
        "template": template if template in TEMPLATES else "classic",
        "accent": accent if re.fullmatch(r"#[0-9a-fA-F]{6}", accent) else "#2a3bd1",
        "personal": {k: _text(personal.get(k), 200) for k in ("name", "title", "email", "phone", "location", "links")},
        "summary": _text(data.get("summary"), 3000),
        "skills": _text(data.get("skills"), 1500),
        "experience": _items(data.get("experience"), ("role", "company", "dates", "bullets")),
        "education": _items(data.get("education"), ("degree", "school", "dates", "details")),
        "projects": _items(data.get("projects"), ("name", "details")),
    }


def _heading(doc, title, color, template):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(10)
    p.paragraph_format.space_after = Pt(3)
    run = p.add_run(title.upper())
    run.bold = True
    run.font.size = Pt(10.5 if template in ("compact", "minimal") else 12)
    if template not in ("classic", "minimal"):
        run.font.color.rgb = color


def _line(doc, text, bold=False, size=None, align=None, color=None):
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(2)
    if align is not None:
        p.alignment = align
    run = p.add_run(text)
    run.bold = bold
    if size:
        run.font.size = Pt(size)
    if color is not None:
        run.font.color.rgb = color
    return p


def build_builder_docx(data):
    data = clean_resume_data(data)
    template = data["template"]
    color = RGBColor.from_string(data["accent"][1:].upper())
    align = WD_ALIGN_PARAGRAPH.CENTER if template in CENTERED else WD_ALIGN_PARAGRAPH.LEFT

    doc = Document()
    for section in doc.sections:
        section.left_margin = section.right_margin = Inches(0.7 if template == "compact" else 0.8)
        section.top_margin = section.bottom_margin = Inches(0.6 if template == "compact" else 0.7)
    normal = doc.styles["Normal"]
    normal.font.name = FONTS.get(template, "Calibri")
    normal.font.size = Pt(10 if template == "compact" else 10.5)

    me = data["personal"]
    if me["name"]:
        _line(doc, me["name"], bold=True, size=20, align=align, color=color if template in ACCENT_NAME else None)
    if me["title"]:
        _line(doc, me["title"], size=12, align=align)
    contact = " | ".join(x for x in (me["email"], me["phone"], me["location"], me["links"]) if x)
    if contact:
        _line(doc, contact, size=9.5, align=align)

    if data["summary"]:
        _heading(doc, "Summary", color, template)
        _line(doc, data["summary"])

    if data["experience"]:
        _heading(doc, "Experience", color, template)
        for job in data["experience"]:
            head = ", ".join(x for x in (job["role"], job["company"]) if x)
            p = _line(doc, head, bold=True)
            if job["dates"]:
                p.add_run("  " + job["dates"]).italic = True
            for bullet in job["bullets"].splitlines():
                bullet = bullet.strip().lstrip("-*\u2022 ").strip()
                if bullet:
                    doc.add_paragraph(bullet, style="List Bullet").paragraph_format.space_after = Pt(1)

    if data["education"]:
        _heading(doc, "Education", color, template)
        for edu in data["education"]:
            head = ", ".join(x for x in (edu["degree"], edu["school"]) if x)
            p = _line(doc, head, bold=True)
            if edu["dates"]:
                p.add_run("  " + edu["dates"]).italic = True
            if edu["details"]:
                _line(doc, edu["details"])

    if data["skills"]:
        _heading(doc, "Skills", color, template)
        _line(doc, data["skills"])

    if data["projects"]:
        _heading(doc, "Projects", color, template)
        for project in data["projects"]:
            _line(doc, project["name"], bold=True)
            if project["details"]:
                _line(doc, project["details"])

    buffer = io.BytesIO()
    doc.save(buffer)
    buffer.seek(0)
    return buffer
