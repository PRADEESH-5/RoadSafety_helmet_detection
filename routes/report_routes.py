from pathlib import Path
from uuid import uuid4

from flask import Blueprint, abort, current_app, flash, redirect, render_template, request, send_file, url_for
from flask_login import current_user, login_required

from database_models import Prediction, db
from services.report_service import (
    generate_csv_report,
    generate_excel_report,
    generate_pdf_report,
)
from utils.decorators import active_user_required


report_bp = Blueprint("reports", __name__, url_prefix="/reports")


@report_bp.route("")
@login_required
@active_user_required
def index():
    return render_template("reports/index.html")


@report_bp.route("/generate", methods=["POST"])
@login_required
@active_user_required
def generate():
    report_format = request.form.get("format", "pdf").lower()
    prediction_id = request.form.get("prediction_id", type=int)
    if prediction_id:
        prediction = db.session.get(Prediction, prediction_id)
        if prediction is None:
            abort(404)
        if not current_user.is_admin and prediction.user_id != current_user.id:
            abort(403)

    user_id = current_user.id
    report_id = uuid4().hex
    generators = {
        "pdf": (generate_pdf_report, "pdf", "application/pdf"),
        "xlsx": (generate_excel_report, "xlsx",
                 "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"),
        "csv": (generate_csv_report, "csv", "text/csv"),
    }
    if report_format not in generators:
        flash("Unsupported report format.", "danger")
        return redirect(url_for("reports.index"))
    generator, extension, mimetype = generators[report_format]
    directory = {
        "pdf": "REPORT_PDF_DIR",
        "xlsx": "REPORT_EXCEL_DIR",
        "csv": "REPORT_CSV_DIR",
    }[report_format]
    path = Path(current_app.config[directory]) / f"road-safety-{report_id}.{extension}"
    generator(str(path), user_id=user_id, prediction_id=prediction_id)
    return send_file(path, as_attachment=True, download_name=path.name, mimetype=mimetype)