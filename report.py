"""
Генерация аналитической PDF-справки NARCOGUARD AI (ReportLab).
Поддерживает кириллицу при наличии шрифта DejaVuSans.ttf в системе.
"""
import io
import os
from datetime import datetime
from typing import Dict

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


FONT_CANDIDATES = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    "C:/Windows/Fonts/arial.ttf",
    "/System/Library/Fonts/Supplemental/Arial.ttf",
]
FONT_BOLD_CANDIDATES = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    "C:/Windows/Fonts/arialbd.ttf",
    "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
]


def _register_fonts():
    regular = "Helvetica"
    bold = "Helvetica-Bold"
    for p in FONT_CANDIDATES:
        if os.path.exists(p):
            try:
                pdfmetrics.registerFont(TTFont("NG-Regular", p))
                regular = "NG-Regular"
                break
            except Exception:
                pass
    for p in FONT_BOLD_CANDIDATES:
        if os.path.exists(p):
            try:
                pdfmetrics.registerFont(TTFont("NG-Bold", p))
                bold = "NG-Bold"
                break
            except Exception:
                pass
    return regular, bold


def build_pdf_report(result: Dict, source_label: str = "Тестовый пример") -> bytes:
    buf = io.BytesIO()
    font_reg, font_bold = _register_fonts()

    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=16 * mm,
        bottomMargin=16 * mm,
        title="NARCOGUARD AI — Аналитическая справка",
    )

    styles = getSampleStyleSheet()
    title_st = ParagraphStyle("NGTitle", parent=styles["Title"], fontName=font_bold, fontSize=18, textColor=colors.HexColor("#071A23"), alignment=0, spaceAfter=4)
    sub_st = ParagraphStyle("NGSub", parent=styles["Normal"], fontName=font_reg, fontSize=10, textColor=colors.HexColor("#475569"), spaceAfter=12)
    h2_st = ParagraphStyle("NGH2", parent=styles["Heading2"], fontName=font_bold, fontSize=12, textColor=colors.HexColor("#0F766E"), spaceBefore=10, spaceAfter=5)
    body_st = ParagraphStyle("NGBody", parent=styles["Normal"], fontName=font_reg, fontSize=10.5, leading=15, textColor=colors.HexColor("#0F172A"))
    note_st = ParagraphStyle("NGNote", parent=styles["Normal"], fontName=font_reg, fontSize=8.5, leading=12, textColor=colors.HexColor("#64748B"))

    risk_hex = result.get("risk_color", "#0F766E")
    now_str = datetime.now().strftime("%d.%m.%Y %H:%M")

    story = [
        Paragraph("NARCOGUARD AI — Аналитическая справка", title_st),
        Paragraph(f"Дата формирования: {now_str} &nbsp;|&nbsp; Источник: {source_label}", sub_st),
    ]

    summary_rows = [
        [Paragraph("<b>Показатель</b>", body_st), Paragraph("<b>Результат анализа</b>", body_st)],
        [Paragraph("Уровень риска", body_st), Paragraph(f"<font color='{risk_hex}'><b>{result.get('risk_level', '')}</b></font>", body_st)],
        [Paragraph("Категория", body_st), Paragraph(result.get("category_title", ""), body_st)],
        [Paragraph("Уверенность модели", body_st), Paragraph(f"{float(result.get('confidence', 0)) * 100:.1f}%", body_st)],
        [Paragraph("Определённый язык", body_st), Paragraph(result.get("language", ""), body_st)],
        [Paragraph("Статус", body_st), Paragraph(result.get("status", ""), body_st)],
    ]
    tbl = Table(summary_rows, colWidths=[58 * mm, 116 * mm])
    tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#E6F4F1")),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
    ]))
    story.append(tbl)

    story.append(Paragraph("Анализируемый фрагмент", h2_st))
    frag_tbl = Table([[Paragraph(result.get("text", "").replace("<", "&lt;").replace(">", "&gt;"), body_st)]], colWidths=[174 * mm])
    frag_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F8FAFC")),
        ("BOX", (0, 0), (-1, -1), 0.8, colors.HexColor("#CBD5E1")),
        ("TOPPADDING", (0, 0), (-1, -1), 8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
        ("LEFTPADDING", (0, 0), (-1, -1), 10),
        ("RIGHTPADDING", (0, 0), (-1, -1), 10),
    ]))
    story.append(frag_tbl)

    story.append(Paragraph("Обоснование оценки (объяснимый ИИ)", h2_st))
    for reason in result.get("reasons", []):
        story.append(Paragraph(f"• {reason}", body_st))
        story.append(Spacer(1, 2))

    story.append(Paragraph("Рекомендация", h2_st))
    story.append(Paragraph(result.get("recommendation", ""), body_st))
    story.append(Spacer(1, 14))

    story.append(Paragraph(
        "<b>Важное ограничение:</b> настоящий отчёт сформирован учебным прототипом NARCOGUARD AI на основании "
        "автоматического анализа текста. Результат отражает исключительно признаки риска и не является "
        "установлением виновности лица или факта правонарушения. Окончательное решение принимает "
        "уполномоченный сотрудник.",
        note_st,
    ))

    doc.build(story)
    return buf.getvalue()
