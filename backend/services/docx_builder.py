"""Turn tailored resume text into a clean, ATS-friendly DOCX."""
import io

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Inches, Pt

from backend.services.resume_tailor import BULLETS, heading_key


def build_docx(text):
    doc = Document()
    for section in doc.sections:
        section.left_margin = section.right_margin = Inches(0.8)
        section.top_margin = section.bottom_margin = Inches(0.7)
    normal = doc.styles["Normal"]
    normal.font.name = "Calibri"
    normal.font.size = Pt(10.5)

    seen_name, in_header = False, True
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        if heading_key(line):
            in_header = False
            p = doc.add_paragraph()
            p.paragraph_format.space_before = Pt(10)
            p.paragraph_format.space_after = Pt(3)
            run = p.add_run(line.rstrip(":").upper())
            run.bold = True
            run.font.size = Pt(12)
        elif in_header:
            p = doc.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            run = p.add_run(line)
            if not seen_name:
                run.bold, run.font.size, seen_name = True, Pt(18), True
            p.paragraph_format.space_after = Pt(2)
        elif line[0] in BULLETS:
            doc.add_paragraph(line[1:].strip(), style="List Bullet").paragraph_format.space_after = Pt(1)
        else:
            doc.add_paragraph(line).paragraph_format.space_after = Pt(2)

    buffer = io.BytesIO()
    doc.save(buffer)
    buffer.seek(0)
    return buffer
