from pathlib import Path
from uuid import uuid4

from flask import Blueprint, current_app, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from database_models import Detection, Prediction, db
from services.detection_service import detect_image
from services.video_service import detect_video
from utils.constants import ALLOWED_IMAGE_EXTS, ALLOWED_VIDEO_EXTS
from utils.decorators import active_user_required
from utils.helpers import get_extension, safe_filename
from utils.validators import validate_image_upload, validate_video_upload


prediction_bp = Blueprint("prediction", __name__, url_prefix="/predict")


def _parse_float(value: str | None, default: float, low: float, high: float) -> float:
    try:
        parsed = float(value) if value not in (None, "") else default
    except (TypeError, ValueError):
        return default
    return min(high, max(low, parsed))


def _parse_int(value: str | None, default: int, low: int, high: int) -> int:
    try:
        parsed = int(value) if value not in (None, "") else default
    except (TypeError, ValueError):
        return default
    return min(high, max(low, parsed))


@prediction_bp.route("", methods=["GET", "POST"])
@login_required
@active_user_required
def upload():
    if request.method == "POST":
        upload_file = request.files.get("media")
        extension = get_extension(upload_file.filename if upload_file else "")
        if extension in ALLOWED_IMAGE_EXTS:
            valid, error = validate_image_upload(
                upload_file, current_app.config["MAX_IMAGE_SIZE_MB"])
            media_type = "image"
        elif extension in ALLOWED_VIDEO_EXTS:
            valid, error = validate_video_upload(
                upload_file, current_app.config["MAX_CONTENT_LENGTH"] // (1024 * 1024))
            media_type = "video"
        else:
            valid, error = False, "Please select a supported image or video."
            media_type = None

        if not valid:
            flash(error, "danger")
            return render_template("prediction/upload.html")

        original_name = safe_filename(upload_file.filename)
        original_path = Path(current_app.config["UPLOAD_ORIGINALS"]) / original_name
        upload_file.save(original_path)

        processed_name = f"processed_{uuid4().hex}.{('mp4' if media_type == 'video' else extension)}"
        processed_path = Path(current_app.config["UPLOAD_PROCESSED"]) / processed_name
        confidence = _parse_float(
            request.form.get("confidence"),
            current_app.config["CONFIDENCE_THRESHOLD"],
            0.05,
            1.0,
        )
        iou = _parse_float(
            request.form.get("iou"),
            current_app.config["IOU_THRESHOLD"],
            0.05,
            1.0,
        )
        frame_stride = _parse_int(request.form.get("frame_stride"), 2, 1, 30)

        if media_type == "image":
            result = detect_image(
                str(original_path), str(processed_path), confidence, iou)
        else:
            result = detect_video(
                str(original_path), str(processed_path), confidence, iou,
                frame_stride=frame_stride,
            )

        if not result["success"]:
            original_path.unlink(missing_ok=True)
            processed_path.unlink(missing_ok=True)
            flash(result["error"] or "Detection failed.", "danger")
            return render_template("prediction/upload.html")

        prediction = Prediction(
            user_id=current_user.id,
            original_filename=upload_file.filename,
            processed_filename=processed_name,
            media_type=media_type,
            helmet_count=result["helmet_count"],
            no_helmet_count=result["no_helmet_count"],
            licence_count=result["licence_count"],
            total_detections=result["total_detections"],
            average_confidence=result["average_confidence"],
            processing_time=result["processing_time"],
        )
        db.session.add(prediction)
        db.session.flush()
        db.session.add_all([
            Detection(
                prediction_id=prediction.id,
                class_name=detection["class_name"],
                confidence=detection["confidence"],
                x1=detection["x1"],
                y1=detection["y1"],
                x2=detection["x2"],
                y2=detection["y2"],
            )
            for detection in result["detections"]
        ])
        db.session.commit()
        return redirect(url_for("history.detail", prediction_id=prediction.id))

    return render_template("prediction/upload.html")