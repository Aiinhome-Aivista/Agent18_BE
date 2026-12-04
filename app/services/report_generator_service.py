"""
Report Generator Agent.
Builds DOCX (python-docx) and PDF (ReportLab) reports from narrative sections + scorecard.
"""
import os
import json
from datetime import datetime, timezone, timedelta
from typing import Dict, Any, List

from docx import Document
from docx.shared import Pt, RGBColor, Inches
from docx.enum.text import WD_ALIGN_PARAGRAPH

from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib import colors
from reportlab.lib.units import inch
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak
)

from app.utils.config import settings
from app.utils.logger import get_logger

logger = get_logger("report_generator_service")


def _stamp(plant: str) -> str:
    return f"{plant.replace(' ', '_')}_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}"


# ---------------- DOCX ----------------
def build_docx(
    plant: str,
    period_type: str,
    period_start: str,
    period_end: str,
    sections: Dict[str, str],
    scorecard: Dict[str, Any],
    anomalies: List[Dict[str, Any]],
    drivers: List[Dict[str, Any]],
) -> str:
    doc = Document()

    # Title
    title = doc.add_heading("Manufacturing Performance Report", level=0)
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER

    sub = doc.add_paragraph()
    sub.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = sub.add_run(f"{plant}  •  {period_type.capitalize()}  •  {period_start} → {period_end}")
    run.font.size = Pt(12)
    run.bold = True

    ist_now = datetime.now(timezone(timedelta(hours=5, minutes=30)))
    doc.add_paragraph(f"Generated: {ist_now.strftime('%Y-%m-%d %H:%M IST')}")
    doc.add_paragraph("")

    # Executive Summary
    doc.add_heading("1. Executive Summary", level=1)
    doc.add_paragraph(sections.get("executive_summary", "unavailable"))

    # KPI Scorecard
    doc.add_heading("2. KPI Scorecard", level=1)
    table = doc.add_table(rows=1, cols=2)
    table.style = "Light Grid Accent 1"
    hdr = table.rows[0].cells
    hdr[0].text = "KPI"
    hdr[1].text = "Value"
    for k, v in scorecard.items():
        row = table.add_row().cells
        row[0].text = str(k).replace("_", " ").title()
        row[1].text = "unavailable" if v is None else str(v)

    # Production
    doc.add_heading("3. Production & Volume Narrative", level=1)
    doc.add_paragraph(sections.get("production", "unavailable"))

    # Scrap & COPQ
    doc.add_heading("4. Scrap & COPQ Analysis", level=1)
    doc.add_paragraph(sections.get("scrap_copq", "unavailable"))

    # Reliability
    doc.add_heading("5. Reliability Commentary", level=1)
    doc.add_paragraph(sections.get("reliability", "unavailable"))

    # Expense
    doc.add_heading("6. Expense & Cost Narrative", level=1)
    doc.add_paragraph(sections.get("expense", "unavailable"))

    # Anomalies
    doc.add_heading("7. Anomaly Callouts", level=1)
    if anomalies:
        a_table = doc.add_table(rows=1, cols=5)
        a_table.style = "Light Grid Accent 1"
        h = a_table.rows[0].cells
        h[0].text = "Type"
        h[1].text = "Line"
        h[2].text = "Date"
        h[3].text = "Severity"
        h[4].text = "Message"
        for a in anomalies[:25]:
            r = a_table.add_row().cells
            r[0].text = str(a.get("type", ""))
            r[1].text = str(a.get("line", ""))
            r[2].text = str(a.get("date", ""))
            r[3].text = str(a.get("severity", ""))
            r[4].text = str(a.get("message", ""))
    else:
        doc.add_paragraph("No anomalies detected.")

    # Drivers
    doc.add_heading("8. Key Drivers", level=1)
    if drivers:
        for d in drivers:
            doc.add_paragraph(f"• {d.get('note','')}")
    else:
        doc.add_paragraph("No key drivers identified.")

    # Recommendations
    doc.add_heading("9. Recommendations & Watchlist", level=1)
    rec = sections.get("recommendations", "")
    if rec:
        for line in [ln.strip(" -•\t") for ln in rec.splitlines() if ln.strip()]:
            doc.add_paragraph(line, style="List Bullet")
    else:
        doc.add_paragraph("No recommendations provided.")

    fname = f"report_{_stamp(plant)}.docx"
    path = os.path.join(settings.REPORT_DIR, fname)
    doc.save(path)
    logger.info(f"DOCX written: {path}")
    return path


# ---------------- PDF ----------------
def build_pdf(
    plant: str,
    period_type: str,
    period_start: str,
    period_end: str,
    sections: Dict[str, str],
    scorecard: Dict[str, Any],
    anomalies: List[Dict[str, Any]],
    drivers: List[Dict[str, Any]],
) -> str:
    fname = f"report_{_stamp(plant)}.pdf"
    path = os.path.join(settings.REPORT_DIR, fname)
    doc = SimpleDocTemplate(path, pagesize=A4,
                            rightMargin=0.6 * inch, leftMargin=0.6 * inch,
                            topMargin=0.6 * inch, bottomMargin=0.6 * inch)

    styles = getSampleStyleSheet()
    h1 = ParagraphStyle("h1c", parent=styles["Heading1"], textColor=colors.HexColor("#0b3d91"))
    h2 = ParagraphStyle("h2c", parent=styles["Heading2"], textColor=colors.HexColor("#0b3d91"))
    body = styles["BodyText"]
    body.spaceAfter = 8

    story = []
    story.append(Paragraph("Manufacturing Performance Report", h1))
    story.append(Paragraph(
        f"<b>{plant}</b> &nbsp;|&nbsp; {period_type.capitalize()} &nbsp;|&nbsp; "
        f"{period_start} &rarr; {period_end}", body))
    ist_now = datetime.now(timezone(timedelta(hours=5, minutes=30)))
    story.append(Paragraph(
        f"Generated: {ist_now.strftime('%Y-%m-%d %H:%M IST')}", body))
    story.append(Spacer(1, 12))

    story.append(Paragraph("1. Executive Summary", h2))
    story.append(Paragraph(sections.get("executive_summary", "unavailable"), body))

    # Add custom styles for the table cells to prevent overflow
    cell_style = ParagraphStyle(
        "TableCell",
        parent=styles["Normal"],
        fontSize=8,
        leading=10,
    )
    cell_bold_style = ParagraphStyle(
        "TableCellBold",
        parent=styles["Normal"],
        fontSize=8,
        leading=10,
        fontName="Helvetica-Bold",
        textColor=colors.white,
    )

    story.append(Paragraph("2. KPI Scorecard", h2))
    rows = [[
        Paragraph("<b>KPI</b>", cell_bold_style),
        Paragraph("<b>Value</b>", cell_bold_style)
    ]]
    for k, v in scorecard.items():
        k_str = str(k).replace("_", " ").title()
        v_str = "unavailable" if v is None else str(v)
        rows.append([
            Paragraph(k_str, cell_style),
            Paragraph(v_str, cell_style)
        ])
    t = Table(rows, colWidths=[2.6 * inch, 2.4 * inch])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0b3d91")),
        ("GRID", (0, 0), (-1, -1), 0.25, colors.grey),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.whitesmoke, colors.white]),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
    ]))
    story.append(t)
    story.append(Spacer(1, 12))

    for h, k in [
        ("3. Production & Volume Narrative", "production"),
        ("4. Scrap & COPQ Analysis", "scrap_copq"),
        ("5. Reliability Commentary", "reliability"),
        ("6. Expense & Cost Narrative", "expense"),
    ]:
        story.append(Paragraph(h, h2))
        story.append(Paragraph(sections.get(k, "unavailable"), body))

    story.append(Paragraph("7. Anomaly Callouts", h2))
    if anomalies:
        a_rows = [[
            Paragraph("<b>Type</b>", cell_bold_style),
            Paragraph("<b>Line</b>", cell_bold_style),
            Paragraph("<b>Date</b>", cell_bold_style),
            Paragraph("<b>Severity</b>", cell_bold_style),
            Paragraph("<b>Message</b>", cell_bold_style)
        ]]
        for a in anomalies[:20]:
            a_rows.append([
                Paragraph(str(a.get("type", "")), cell_style),
                Paragraph(str(a.get("line", "")), cell_style),
                Paragraph(str(a.get("date", "")), cell_style),
                Paragraph(str(a.get("severity", "")), cell_style),
                Paragraph(str(a.get("message", "")), cell_style),
            ])
        at = Table(a_rows, colWidths=[1.1 * inch, 0.7 * inch, 0.9 * inch, 0.7 * inch, 2.4 * inch])
        at.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0b3d91")),
            ("GRID", (0, 0), (-1, -1), 0.25, colors.grey),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
        ]))
        story.append(at)
    else:
        story.append(Paragraph("No anomalies detected.", body))

    story.append(Spacer(1, 12))
    story.append(Paragraph("8. Key Drivers", h2))
    if drivers:
        for d in drivers:
            story.append(Paragraph(f"• {d.get('note','')}", body))
    else:
        story.append(Paragraph("No key drivers identified.", body))

    story.append(Paragraph("9. Recommendations & Watchlist", h2))
    rec = sections.get("recommendations", "")
    if rec:
        for line in [ln.strip(" -•\t") for ln in rec.splitlines() if ln.strip()]:
            story.append(Paragraph(f"• {line}", body))
    else:
        story.append(Paragraph("No recommendations provided.", body))

    doc.build(story)
    logger.info(f"PDF written: {path}")
    return path
