"""Generate downloadable reports for saved predictions."""
from __future__ import annotations

import csv
from pathlib import Path

from openpyxl import Workbook
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from database_models import Prediction


def _predictions_for(user_id: int | None, prediction_id: int | None) -> list[Prediction]:
    query = Prediction.query
    if prediction_id is not None:
        query = query.filter(Prediction.id == prediction_id)
    if user_id is not None:
        query = query.filter(Prediction.user_id == user_id)
    return query.order_by(Prediction.created_at.desc()).all()


def _rows(predictions: list[Prediction]) -> list[list]:
    return [
        [
            p.id,
            p.created_at.strftime("%Y-%m-%d %H:%M"),
            p.original_filename,
            p.media_type,
            p.helmet_count,
            p.no_helmet_count,
            p.licence_count,
            p.total_detections,
            f"{p.average_confidence:.2%}",
        ]
        for p in predictions
    ]


def generate_csv_report(
    output_path: str,
    user_id: int | None = None,
    prediction_id: int | None = None,
) -> str:
    predictions = _predictions_for(user_id, prediction_id)
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    headers = [
        "ID", "Created", "File", "Media", "With Helmet", "Without Helmet",
        "Licence", "Total", "Average Confidence",
    ]
    with open(output_path, "w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(headers)
        writer.writerows(_rows(predictions))
    return output_path


def generate_excel_report(
    output_path: str,
    user_id: int | None = None,
    prediction_id: int | None = None,
) -> str:
    predictions = _predictions_for(user_id, prediction_id)
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Predictions"
    headers = [
        "ID", "Created", "File", "Media", "With Helmet", "Without Helmet",
        "Licence", "Total", "Average Confidence",
    ]
    sheet.append(headers)
    for row in _rows(predictions):
        sheet.append(row)
    for column in sheet.columns:
        column[0].font = column[0].font.copy(bold=True)
        column[0].fill = column[0].fill.copy(
            fgColor="DDEBF7", fill_type="solid")
        sheet.column_dimensions[column[0].column_letter].width = 22
    sheet.freeze_panes = "A2"
    sheet.auto_filter.ref = sheet.dimensions
    workbook.save(output_path)
    return output_path


def generate_pdf_report(
    output_path: str,
    user_id: int | None = None,
    prediction_id: int | None = None,
) -> str:
    predictions = _predictions_for(user_id, prediction_id)
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    document = SimpleDocTemplate(output_path, pagesize=A4)
    styles = getSampleStyleSheet()
    story = [
        Paragraph("Road Safety Detection Report", styles["Title"]),
        Paragraph(
            f"{len(predictions)} prediction(s) included.",
            styles["Normal"],
        ),
        Spacer(1, 0.2 * inch),
    ]
    headers = ["ID", "Date", "File", "Type", "Helmet", "No Helmet", "Licence", "Total"]
    data = [headers]
    for prediction in predictions:
        data.append([
            str(prediction.id),
            prediction.created_at.strftime("%Y-%m-%d"),
            prediction.original_filename[:24],
            prediction.media_type,
            str(prediction.helmet_count),
            str(prediction.no_helmet_count),
            str(prediction.licence_count),
            str(prediction.total_detections),
        ])
    table = Table(data, repeatRows=1)
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0f172a")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
        ("FONTSIZE", (0, 0), (-1, -1), 7),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ]))
    story.append(table)
    document.build(story)
    return output_path