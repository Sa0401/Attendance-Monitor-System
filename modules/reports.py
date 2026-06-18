"""
reports.py – Report generation module.
Produces CSV, Excel (xlsx), and PDF exports of attendance data.
"""

import io
import csv
from datetime import date, timedelta

from modules.database import get_attendance_records


# ─────────────────────────────────────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────────────────────────────────────

def _get_records(date_from: str, date_to: str, **kwargs) -> list:
    return get_attendance_records(date_from=date_from, date_to=date_to, **kwargs)


def _default_range(period: str):
    today = date.today()
    if period == "weekly":
        return (today - timedelta(days=6)).isoformat(), today.isoformat()
    if period == "monthly":
        return today.replace(day=1).isoformat(), today.isoformat()
    # daily
    return today.isoformat(), today.isoformat()


# ─────────────────────────────────────────────────────────────────────────────
# CSV
# ─────────────────────────────────────────────────────────────────────────────

def generate_csv(date_from: str = None, date_to: str = None, period: str = "daily") -> bytes:
    """Return UTF-8 CSV bytes."""
    if not date_from or not date_to:
        date_from, date_to = _default_range(period)

    records = _get_records(date_from, date_to)
    output  = io.StringIO()
    writer  = csv.writer(output)
    writer.writerow(["#", "Student ID", "Name", "Department", "Date", "Time", "Status"])
    for i, r in enumerate(records, 1):
        writer.writerow([i, r["student_id"], r["name"], r["department"],
                         r["date"], r["time"], r["status"]])
    return output.getvalue().encode("utf-8-sig")


# ─────────────────────────────────────────────────────────────────────────────
# Excel
# ─────────────────────────────────────────────────────────────────────────────

def generate_excel(date_from: str = None, date_to: str = None, period: str = "daily") -> bytes:
    """Return .xlsx file bytes."""
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
    from openpyxl.utils import get_column_letter

    if not date_from or not date_to:
        date_from, date_to = _default_range(period)

    records = _get_records(date_from, date_to)

    wb = Workbook()
    ws = wb.active
    ws.title = "Attendance Report"

    # ── Header row ──────────────────────────────────────────────────────────
    HEADER_FILL  = PatternFill("solid", fgColor="1E293B")
    HEADER_FONT  = Font(bold=True, color="E2E8F0", size=11)
    PRESENT_FILL = PatternFill("solid", fgColor="14532D")
    thin         = Side(style="thin", color="334155")
    BORDER       = Border(left=thin, right=thin, top=thin, bottom=thin)

    headers = ["#", "Student ID", "Name", "Department", "Date", "Time", "Status"]
    ws.append(headers)
    for col_idx, _ in enumerate(headers, 1):
        cell = ws.cell(row=1, column=col_idx)
        cell.fill   = HEADER_FILL
        cell.font   = HEADER_FONT
        cell.alignment = Alignment(horizontal="center", vertical="center")
        cell.border = BORDER

    ws.row_dimensions[1].height = 26

    # ── Data rows ───────────────────────────────────────────────────────────
    for i, r in enumerate(records, 1):
        row_data = [i, r["student_id"], r["name"], r["department"],
                    r["date"], r["time"], r["status"]]
        ws.append(row_data)
        bg = "0F2A1A" if (i % 2 == 0) else "0D1F35"
        row_fill = PatternFill("solid", fgColor=bg)
        for col_idx in range(1, 8):
            cell = ws.cell(row=i + 1, column=col_idx)
            cell.fill   = row_fill
            cell.font   = Font(color="CBD5E1")
            cell.border = BORDER
            cell.alignment = Alignment(horizontal="center")
        if r["status"] == "Present":
            ws.cell(row=i + 1, column=7).fill = PRESENT_FILL

    # ── Column widths ────────────────────────────────────────────────────────
    widths = [5, 12, 22, 18, 14, 10, 10]
    for i, w in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(i)].width = w

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


# ─────────────────────────────────────────────────────────────────────────────
# PDF
# ─────────────────────────────────────────────────────────────────────────────

def generate_pdf(date_from: str = None, date_to: str = None, period: str = "daily") -> bytes:
    """Return PDF bytes using ReportLab."""
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib           import colors
    from reportlab.lib.styles    import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.units     import cm
    from reportlab.platypus      import (SimpleDocTemplate, Table, TableStyle,
                                         Paragraph, Spacer)

    if not date_from or not date_to:
        date_from, date_to = _default_range(period)

    records = _get_records(date_from, date_to)

    buf  = io.BytesIO()
    doc  = SimpleDocTemplate(buf, pagesize=landscape(A4),
                              leftMargin=1.5*cm, rightMargin=1.5*cm,
                              topMargin=1.5*cm, bottomMargin=1.5*cm)

    styles   = getSampleStyleSheet()
    title_st = ParagraphStyle("title", parent=styles["Title"],
                               fontSize=16, textColor=colors.HexColor("#6366F1"),
                               spaceAfter=6)
    sub_st   = ParagraphStyle("sub",  parent=styles["Normal"],
                               fontSize=9, textColor=colors.HexColor("#94A3B8"),
                               spaceAfter=12)

    elements = [
        Paragraph("Attendance Monitoring System – Report", title_st),
        Paragraph(f"Period: {date_from}  →  {date_to}     "
                  f"Total Records: {len(records)}", sub_st),
        Spacer(1, 0.3*cm),
    ]

    # Table data
    table_data = [["#", "Student ID", "Name", "Department", "Date", "Time", "Status"]]
    for i, r in enumerate(records, 1):
        table_data.append([
            str(i), r["student_id"], r["name"], r["department"],
            r["date"], r["time"], r["status"]
        ])

    col_widths = [1*cm, 3*cm, 5*cm, 4.5*cm, 3*cm, 2.5*cm, 2.5*cm]
    table = Table(table_data, colWidths=col_widths, repeatRows=1)
    table.setStyle(TableStyle([
        ("BACKGROUND",  (0, 0), (-1, 0), colors.HexColor("#1E293B")),
        ("TEXTCOLOR",   (0, 0), (-1, 0), colors.HexColor("#E2E8F0")),
        ("FONTNAME",    (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE",    (0, 0), (-1, 0), 9),
        ("ALIGN",       (0, 0), (-1, -1), "CENTER"),
        ("VALIGN",      (0, 0), (-1, -1), "MIDDLE"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1),
         [colors.HexColor("#0F172A"), colors.HexColor("#0D1F35")]),
        ("TEXTCOLOR",   (0, 1), (-1, -1), colors.HexColor("#CBD5E1")),
        ("FONTSIZE",    (0, 1), (-1, -1), 8),
        ("GRID",        (0, 0), (-1, -1), 0.5, colors.HexColor("#334155")),
        ("ROWHEIGHT",   (0, 0), (-1, -1), 18),
    ]))

    elements.append(table)
    doc.build(elements)
    return buf.getvalue()
