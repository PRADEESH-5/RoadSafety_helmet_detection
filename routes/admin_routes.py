import csv
import json
from datetime import datetime
from pathlib import Path
from uuid import uuid4

from flask import (
    Blueprint,
    abort,
    current_app,
    flash,
    redirect,
    render_template,
    request,
    send_from_directory,
    url_for,
)
from flask_login import current_user, login_required
from sqlalchemy import func, or_
from werkzeug.utils import secure_filename

from database_models import ModelInformation, Prediction, User, db
from services.analytics_service import get_analytics_summary, get_class_distribution
from services.model_service import get_model_service
from services.report_service import (
    generate_csv_report,
    generate_excel_report,
    generate_pdf_report,
)
from utils.constants import ROLE_ADMIN, ROLE_USER
from utils.decorators import admin_required
from utils.helpers import paginate
from utils.validators import password_strength

admin_bp = Blueprint("admin", __name__, url_prefix="/admin")

_REPORT_FORMATS = {
    "pdf": ("REPORT_PDF_DIR", generate_pdf_report, "application/pdf"),
    "xlsx": (
        "REPORT_EXCEL_DIR",
        generate_excel_report,
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    ),
    "csv": ("REPORT_CSV_DIR", generate_csv_report, "text/csv"),
}


def _dir_stats(directory: str) -> dict:
    path = Path(directory)
    if not path.exists():
        return {"files": 0, "size_mb": 0.0}
    files = [item for item in path.iterdir() if item.is_file()]
    total_bytes = sum(item.stat().st_size for item in files)
    return {"files": len(files), "size_mb": round(total_bytes / (1024 * 1024), 2)}


def _tail_log(log_dir: str, lines: int = 30) -> list[str]:
    log_file = Path(log_dir) / "app.log"
    if not log_file.is_file():
        return []
    content = log_file.read_text(encoding="utf-8", errors="replace").splitlines()
    return content[-lines:]


def _list_saved_reports(fmt_filter: str = "", query_text: str = "") -> list[dict]:
    items: list[dict] = []
    q_lower = query_text.strip().lower()
    for fmt, (cfg_key, _gen, _mime) in _REPORT_FORMATS.items():
        if fmt_filter and fmt != fmt_filter:
            continue
        directory = Path(current_app.config[cfg_key])
        if not directory.is_dir():
            continue
        for file_path in directory.iterdir():
            if not file_path.is_file():
                continue
            if q_lower and q_lower not in file_path.name.lower():
                continue
            stat = file_path.stat()
            items.append({
                "filename": file_path.name,
                "format": fmt,
                "size_kb": round(stat.st_size / 1024, 1),
                "modified_at": datetime.fromtimestamp(stat.st_mtime),
                "mtime": stat.st_mtime,
            })
    items.sort(key=lambda item: item["mtime"], reverse=True)
    return items


@admin_bp.route("")
@login_required
@admin_required
def dashboard():
    summary = get_analytics_summary(user_id=None)
    distribution = get_class_distribution(user_id=None)
    active_users = User.query.filter_by(_is_active=True).count()
    admin_count = User.query.filter_by(role=ROLE_ADMIN).count()
    recent_predictions = (
        Prediction.query.order_by(Prediction.created_at.desc()).limit(6).all()
    )
    return render_template(
        "admin/dashboard.html",
        active_tab="overview",
        users_count=User.query.count(),
        active_users=active_users,
        admin_count=admin_count,
        predictions_count=summary["total_predictions"],
        summary=summary,
        distribution=distribution,
        recent_predictions=recent_predictions,
        model=ModelInformation.query.first(),
        model_health=get_model_service().health(),
    )


@admin_bp.route("/users")
@login_required
@admin_required
def users():
    q = request.args.get("q", "").strip()
    role = request.args.get("role", "").strip().upper()
    status = request.args.get("status", "").strip().lower()

    query = User.query
    if q:
        pattern = f"%{q}%"
        query = query.filter(
            or_(User.full_name.ilike(pattern), User.email.ilike(pattern))
        )
    if role in {ROLE_USER, ROLE_ADMIN}:
        query = query.filter(User.role == role)
    if status == "active":
        query = query.filter(User._is_active.is_(True))
    elif status == "inactive":
        query = query.filter(User._is_active.is_(False))

    query = query.order_by(User.created_at.desc())
    pagination = paginate(query, request.args.get("page", 1), 20)

    counts_rows = (
        db.session.query(Prediction.user_id, func.count(Prediction.id))
        .group_by(Prediction.user_id)
        .all()
    )
    prediction_counts = {uid: int(cnt) for uid, cnt in counts_rows}

    return render_template(
        "admin/users.html",
        active_tab="users",
        pagination=pagination,
        prediction_counts=prediction_counts,
        q=q,
        role_filter=role,
        status_filter=status,
    )


@admin_bp.route("/users/create", methods=["POST"])
@login_required
@admin_required
def create_user():
    full_name = request.form.get("full_name", "").strip()
    email = request.form.get("email", "").strip().lower()
    phone = request.form.get("phone", "").strip() or "N/A"
    role = request.form.get("role", ROLE_USER).strip().upper()
    password = request.form.get("password", "")

    valid_pw, pw_error = password_strength(password)
    if len(full_name) < 2:
        flash("Full name must be at least 2 characters.", "danger")
    elif "@" not in email or "." not in email:
        flash("Please enter a valid email address.", "danger")
    elif role not in {ROLE_USER, ROLE_ADMIN}:
        flash("Invalid role selected.", "danger")
    elif not valid_pw:
        flash(pw_error, "danger")
    elif User.query.filter_by(email=email).first():
        flash("A user with that email already exists.", "danger")
    else:
        user = User(
            full_name=full_name,
            email=email,
            phone=phone,
            role=role,
            is_active=True,
        )
        user.set_password(password)
        db.session.add(user)
        db.session.commit()

    return redirect(url_for("admin.users"))


@admin_bp.route("/users/<int:user_id>/toggle", methods=["POST"])
@login_required
@admin_required
def toggle_user(user_id):
    user = db.session.get(User, user_id)
    if user is None:
        abort(404)
    if user.role == ROLE_ADMIN:
        flash("Administrator accounts cannot be deactivated.", "danger")
    else:
        user.is_active = not user.is_active
        db.session.commit()
    return redirect(url_for("admin.users"))


@admin_bp.route("/users/<int:user_id>/role", methods=["POST"])
@login_required
@admin_required
def change_role(user_id):
    user = db.session.get(User, user_id)
    if user is None:
        abort(404)
    role = request.form.get("role")
    if role not in {ROLE_USER, ROLE_ADMIN}:
        flash("Invalid role.", "danger")
    elif user.id == current_user.id and role != ROLE_ADMIN:
        flash("You cannot demote your own administrator account.", "danger")
    else:
        user.role = role
        db.session.commit()
    return redirect(url_for("admin.users"))


@admin_bp.route("/users/<int:user_id>/delete", methods=["POST"])
@login_required
@admin_required
def delete_user(user_id):
    user = db.session.get(User, user_id)
    if user is None:
        abort(404)
    if user.id == current_user.id or user.role == ROLE_ADMIN:
        flash("Administrator accounts cannot be deleted.", "danger")
        return redirect(url_for("admin.users"))

    processed_files = [
        p.processed_filename for p in user.predictions.all() if p.processed_filename
    ]
    db.session.delete(user)
    db.session.commit()

    processed_dir = Path(current_app.config["UPLOAD_PROCESSED"])
    for fname in processed_files:
        (processed_dir / fname).unlink(missing_ok=True)

    return redirect(url_for("admin.users"))


@admin_bp.route("/predictions")
@login_required
@admin_required
def predictions():
    q = request.args.get("q", "").strip()
    media_type = request.args.get("media_type", "").strip().lower()
    violations_only = request.args.get("violations", "") == "1"

    query = Prediction.query.join(User)
    if q:
        pattern = f"%{q}%"
        query = query.filter(
            or_(
                Prediction.original_filename.ilike(pattern),
                User.email.ilike(pattern),
                User.full_name.ilike(pattern),
            )
        )
    if media_type in {"image", "video"}:
        query = query.filter(Prediction.media_type == media_type)
    if violations_only:
        query = query.filter(Prediction.no_helmet_count > 0)

    query = query.order_by(Prediction.created_at.desc())
    pagination = paginate(query, request.args.get("page", 1), 15)

    return render_template(
        "admin/predictions.html",
        active_tab="predictions",
        pagination=pagination,
        q=q,
        media_type=media_type,
        violations_only=violations_only,
    )


@admin_bp.route("/predictions/<int:prediction_id>/delete", methods=["POST"])
@login_required
@admin_required
def delete_prediction(prediction_id):
    prediction = db.session.get(Prediction, prediction_id)
    if prediction is None:
        abort(404)
    processed_name = prediction.processed_filename
    db.session.delete(prediction)
    db.session.commit()
    if processed_name:
        (Path(current_app.config["UPLOAD_PROCESSED"]) / processed_name).unlink(
            missing_ok=True
        )
    return redirect(url_for("admin.predictions"))


@admin_bp.route("/reports")
@login_required
@admin_required
def reports():
    selected_user_id = request.args.get("user_id", type=int)
    fmt_filter = request.args.get("format", "").strip().lower()
    if fmt_filter not in _REPORT_FORMATS:
        fmt_filter = ""
    q = request.args.get("q", "").strip()

    all_users = User.query.order_by(User.full_name.asc()).all()
    user_prediction_counts = dict(
        db.session.query(Prediction.user_id, func.count(Prediction.id))
        .group_by(Prediction.user_id)
        .all()
    )
    saved_reports = _list_saved_reports(fmt_filter=fmt_filter, query_text=q)

    return render_template(
        "admin/reports.html",
        active_tab="reports",
        users=all_users,
        user_prediction_counts=user_prediction_counts,
        selected_user_id=selected_user_id,
        saved_reports=saved_reports,
        fmt_filter=fmt_filter,
        q=q,
    )


@admin_bp.route("/reports/generate", methods=["POST"])
@login_required
@admin_required
def generate_user_report():
    report_format = request.form.get("format", "pdf").strip().lower()
    target_user_id = request.form.get("user_id", type=int)

    if report_format not in _REPORT_FORMATS:
        flash("Unsupported report format.", "danger")
        return redirect(url_for("admin.reports"))

    if target_user_id:
        target_user = db.session.get(User, target_user_id)
        if target_user is None:
            abort(404)
        slug = secure_filename(target_user.email.split("@")[0]) or f"user-{target_user.id}"
    else:
        slug = "all-users"

    cfg_key, generator, _mimetype = _REPORT_FORMATS[report_format]
    filename = f"road-safety-{slug}-{uuid4().hex[:10]}.{report_format}"
    output_path = Path(current_app.config[cfg_key]) / filename
    generator(str(output_path), user_id=target_user_id, prediction_id=None)

    return redirect(url_for("admin.reports", user_id=target_user_id or ""))


@admin_bp.route("/reports/download/<fmt>/<filename>")
@login_required
@admin_required
def download_report(fmt, filename):
    fmt = fmt.lower()
    if fmt not in _REPORT_FORMATS:
        abort(404)
    safe_name = secure_filename(filename)
    if not safe_name or safe_name != filename:
        abort(404)
    cfg_key, _generator, mimetype = _REPORT_FORMATS[fmt]
    directory = Path(current_app.config[cfg_key])
    if not (directory / safe_name).is_file():
        abort(404)
    return send_from_directory(
        str(directory), safe_name, as_attachment=True, mimetype=mimetype
    )


@admin_bp.route("/reports/delete/<fmt>/<filename>", methods=["POST"])
@login_required
@admin_required
def delete_report(fmt, filename):
    fmt = fmt.lower()
    if fmt not in _REPORT_FORMATS:
        abort(404)
    safe_name = secure_filename(filename)
    if not safe_name or safe_name != filename:
        abort(404)
    cfg_key = _REPORT_FORMATS[fmt][0]
    target = Path(current_app.config[cfg_key]) / safe_name
    if not target.is_file():
        abort(404)
    try:
        target.unlink(missing_ok=True)
    except PermissionError:
        flash(f"Report {safe_name} is currently in use; try again shortly.", "danger")
    return redirect(url_for("admin.reports"))


@admin_bp.route("/model")
@login_required
@admin_required
def model_info():
    storage = {
        "Original uploads": _dir_stats(current_app.config["UPLOAD_ORIGINALS"]),
        "Processed media": _dir_stats(current_app.config["UPLOAD_PROCESSED"]),
        "PDF reports": _dir_stats(current_app.config["REPORT_PDF_DIR"]),
        "Excel reports": _dir_stats(current_app.config["REPORT_EXCEL_DIR"]),
        "CSV reports": _dir_stats(current_app.config["REPORT_CSV_DIR"]),
    }
    return render_template(
        "admin/model.html",
        active_tab="model",
        model=ModelInformation.query.first(),
        model_health=get_model_service().health(),
        storage=storage,
        log_lines=_tail_log(current_app.config["LOG_DIR"]),
    )


@admin_bp.route("/model/sync", methods=["POST"])
@login_required
@admin_required
def sync_model_metrics():
    base_dir = Path(current_app.config["BASE_DIR"])
    eval_json = base_dir / "RoadSafety_Model_Complete" / "evaluation_metrics.json"
    eval_csv = base_dir / "RoadSafety_Model_Complete" / "evaluation_metrics.csv"
    metadata_path = Path(current_app.config["MODEL_METADATA_PATH"])

    metrics: dict[str, float | None] = {}
    classes: list[str] | None = None
    model_name: str | None = None

    if eval_json.is_file():
        try:
            ev = json.loads(eval_json.read_text(encoding="utf-8"))
            em = ev.get("evaluation_metrics") or {}
            metrics = {
                "precision": em.get("precision"),
                "recall": em.get("recall"),
                "map50": em.get("mAP50"),
                "map50_95": em.get("mAP50_95"),
            }
            if isinstance(ev.get("classes"), list) and ev["classes"]:
                classes = [str(c) for c in ev["classes"]]
            if ev.get("model") or ev.get("task"):
                model_name = " ".join(
                    part for part in (ev.get("model"), ev.get("task")) if part
                )
        except (json.JSONDecodeError, TypeError):
            pass
    elif eval_csv.is_file():
        with eval_csv.open("r", encoding="utf-8") as fh:
            for row in csv.DictReader(fh):
                name = (row.get("Metric") or "").strip()
                try:
                    val = float(row.get("Value", ""))
                except (TypeError, ValueError):
                    continue
                if name == "metrics/precision(B)":
                    metrics["precision"] = val
                elif name == "metrics/recall(B)":
                    metrics["recall"] = val
                elif name == "metrics/mAP50(B)":
                    metrics["map50"] = val
                elif name == "metrics/mAP50-95(B)":
                    metrics["map50_95"] = val

    payload = {}
    if metadata_path.is_file():
        try:
            payload = json.loads(metadata_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            payload = {}

    info = ModelInformation.query.first()
    if info is None:
        info = ModelInformation(
            model_name=model_name or payload.get("model_name", "YOLO26n Helmet Detection"),
            model_version=payload.get("model_version", "2.0"),
            training_epochs=payload.get("training_epochs"),
            image_size=payload.get("image_size"),
            model_path=current_app.config["MODEL_PATH"],
        )
        db.session.add(info)
    else:
        if model_name or payload.get("model_name"):
            info.model_name = model_name or payload["model_name"]
        if payload.get("model_version"):
            info.model_version = payload["model_version"]
        if payload.get("training_epochs") is not None:
            info.training_epochs = payload["training_epochs"]
        if payload.get("image_size") is not None:
            info.image_size = payload["image_size"]
        info.model_path = current_app.config["MODEL_PATH"]

    if classes or payload.get("classes"):
        info.classes = classes or payload["classes"]

    info.precision = metrics.get("precision", payload.get("precision", info.precision))
    info.recall = metrics.get("recall", payload.get("recall", info.recall))
    info.map50 = metrics.get("map50", payload.get("map50", info.map50))
    info.map50_95 = metrics.get("map50_95", payload.get("map50_95", info.map50_95))
    db.session.commit()

    return redirect(url_for("admin.model_info"))
