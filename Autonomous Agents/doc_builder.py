"""
doc_builder.py
--------------
Turns the agent's final structured content (a Python dict of sections)
into a polished .docx file using python-docx.

The structure is generic enough to render proposals, reports, project
plans, meeting minutes, SOPs, etc. -- any "title + sections (+ optional
table)" shaped document.
"""

import os
from docx import Document
from docx.shared import Pt, Inches, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn

ACCENT_COLOR = RGBColor(0x1F, 0x4E, 0x79)  # dark blue
TEXT_COLOR = RGBColor(0x22, 0x22, 0x22)


def _set_cell_background(cell, color_hex="1F4E79"):
    """Helper to shade a table cell (python-docx has no high-level API for this)."""
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = tc_pr.makeelement(qn("w:shd"), {
        qn("w:val"): "clear", qn("w:color"): "auto", qn("w:fill"): color_hex
    })
    tc_pr.append(shd)


def build_document(content: dict, output_path: str) -> str:
    """
    content expected shape:
    {
        "title": str,
        "subtitle": str (optional),
        "sections": [
            {"heading": str, "paragraphs": [str, ...], "bullets": [str, ...] (optional),
             "table": {"headers": [...], "rows": [[...], ...]} (optional)},
            ...
        ],
        "meta": {"date": str, "prepared_for": str, ...} (optional, rendered under title)
    }
    """
    doc = Document()

    # Base style
    style = doc.styles["Normal"]
    style.font.name = "Calibri"
    style.font.size = Pt(11)
    style.font.color.rgb = TEXT_COLOR

    # Margins
    for section in doc.sections:
        section.top_margin = Inches(1)
        section.bottom_margin = Inches(1)
        section.left_margin = Inches(1)
        section.right_margin = Inches(1)

    # Title
    title = doc.add_heading(content.get("title", "Document"), level=0)
    for run in title.runs:
        run.font.color.rgb = ACCENT_COLOR

    # Subtitle
    if content.get("subtitle"):
        sub = doc.add_paragraph(content["subtitle"])
        sub.runs[0].italic = True
        sub.runs[0].font.size = Pt(12)
        sub.runs[0].font.color.rgb = RGBColor(0x55, 0x55, 0x55)

    # Meta block (date, prepared for, etc.)
    meta = content.get("meta", {})
    if meta:
        for key, value in meta.items():
            p = doc.add_paragraph()
            run_label = p.add_run(f"{key}: ")
            run_label.bold = True
            run_label.font.size = Pt(10)
            run_value = p.add_run(str(value))
            run_value.font.size = Pt(10)

    doc.add_paragraph()  # spacer

    # Sections
    for sec in content.get("sections", []):
        heading = doc.add_heading(sec.get("heading", ""), level=1)
        for run in heading.runs:
            run.font.color.rgb = ACCENT_COLOR

        for para in sec.get("paragraphs", []):
            doc.add_paragraph(para)

        if sec.get("bullets"):
            for bullet in sec["bullets"]:
                doc.add_paragraph(bullet, style="List Bullet")

        if sec.get("table"):
            table_data = sec["table"]
            headers = table_data.get("headers", [])
            rows = table_data.get("rows", [])
            if headers:
                table = doc.add_table(rows=1, cols=len(headers))
                table.alignment = WD_TABLE_ALIGNMENT.CENTER
                table.style = "Table Grid"
                hdr_cells = table.rows[0].cells
                for i, h in enumerate(headers):
                    hdr_cells[i].text = str(h)
                    _set_cell_background(hdr_cells[i], "1F4E79")
                    for p in hdr_cells[i].paragraphs:
                        for r in p.runs:
                            r.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
                            r.font.bold = True
                for row in rows:
                    row_cells = table.add_row().cells
                    for i, val in enumerate(row):
                        row_cells[i].text = str(val)
            doc.add_paragraph()

    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    doc.save(output_path)
    return output_path
