from pathlib import Path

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

from database_models import Prediction, db
from utils.decorators import active_user_required, ownership_required
from utils.helpers import paginate


history_bp = Blueprint("history", __name__, url_prefix="/history")


@history_bp.route("")
@login_required
@active_user_required
def list_predictions():
    query = Prediction.query.filter(Prediction.user_id == current_user.id)
    media_type = request.args.get("media_type", "").strip().lower()
    if media_type in {"image", "video"}:
        query = query.filter(Prediction.media_type == media_type)
    query = query.order_by(Prediction.created_at.desc())
    pagination = paginate(query, request.args.get("page", 1), 15)
    return render_template(
        "history/list.html",
        pagination=pagination,
        media_type=media_type,
    )


@history_bp.route("/<int:prediction_id>")
@login_required
@active_user_required
@ownership_required(Prediction)
def detail(prediction_id):
    prediction = db.session.get(Prediction, prediction_id)
    return render_template("history/detail.html", prediction=prediction)


@history_bp.route("/<int:prediction_id>/media")
@login_required
@active_user_required
@ownership_required(Prediction)
def media(prediction_id):
    prediction = db.session.get(Prediction, prediction_id)
    if not prediction or not prediction.processed_filename:
        abort(404)
    processed_dir = Path(current_app.config["UPLOAD_PROCESSED"])
    file_path = processed_dir / prediction.processed_filename
    if not file_path.is_file():
        abort(404)
    return send_from_directory(str(processed_dir), prediction.processed_filename)


@history_bp.route("/<int:prediction_id>/delete", methods=["POST"])
@login_required
@active_user_required
@ownership_required(Prediction)
def delete(prediction_id):
    prediction = db.session.get(Prediction, prediction_id)
    processed_path = Path(current_app.config["UPLOAD_PROCESSED"]) / (
        prediction.processed_filename or ""
    )
    db.session.delete(prediction)
    db.session.commit()
    if processed_path.name:
        processed_path.unlink(missing_ok=True)
    return redirect(url_for("history.list_predictions"))