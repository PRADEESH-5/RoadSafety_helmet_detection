"""
Live webcam prediction — one frame per request, no background threads.

POST /prediction/live/frame
    Accepts either:
      1) Raw image/jpeg (or image/png) binary body with query params:
         ?confidence=0.25&iou=0.45&imgsz=256&save=0&include_annotated=0
      2) JSON {
             image: "data:image/jpeg;base64,...",
             save: bool,
             confidence?: float,
             iou?: float,
             imgsz?: int,
             include_annotated?: bool
         }
    Response: {
        success, annotated, detections, frame_width, frame_height,
        counts, confidence, processing_time, prediction_id
    } or {success: false, error}

GET /prediction/live
    Renders templates/live_prediction.html
"""
from __future__ import annotations

import base64
import binascii
import logging
import time
from datetime import datetime
from pathlib import Path
from uuid import uuid4

import cv2
import numpy as np
import torch
from flask import Blueprint, current_app, jsonify, render_template, request
from flask_login import current_user, login_required

from database_models import Detection, Prediction, db
from services.detection_service import _class_bucket, _draw_annotations
from services.model_service import get_model_service
from utils.constants import CLASS_LICENCE, CLASS_WITH_HELMET, CLASS_WITHOUT_HELMET
from utils.decorators import active_user_required

log = logging.getLogger(__name__)

live_bp = Blueprint("live", __name__, url_prefix="/prediction/live")

_MAX_FRAME_BYTES = 10 * 1024 * 1024  # 10 MB decoded cap
_ALLOWED_IMGSZ = {256, 320, 416, 480, 640}
_CPU_THREADS_CONFIGURED = False


def _configure_cpu_threads() -> None:
    global _CPU_THREADS_CONFIGURED
    if _CPU_THREADS_CONFIGURED or torch.cuda.is_available():
        return
    try:
        if torch.get_num_threads() > 4:
            torch.set_num_threads(4)
    except Exception:
        pass
    _CPU_THREADS_CONFIGURED = True


def _parse_threshold(value, default: float) -> float:
    try:
        parsed = float(value) if value not in (None, "") else default
    except (TypeError, ValueError):
        return default
    return min(1.0, max(0.05, parsed))


def _parse_imgsz(value, default: int = 256) -> int:
    try:
        parsed = int(value) if value not in (None, "") else default
    except (TypeError, ValueError):
        return default
    if parsed in _ALLOWED_IMGSZ:
        return parsed
    return min(_ALLOWED_IMGSZ, key=lambda candidate: abs(candidate - parsed))


def _parse_bool(value, default: bool = False) -> bool:
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in {"1", "true", "yes", "on"}


def _decode_raw_bytes(raw_bytes: bytes) -> np.ndarray | None:
    if not raw_bytes or len(raw_bytes) > _MAX_FRAME_BYTES:
        return None
    arr = np.frombuffer(raw_bytes, dtype=np.uint8)
    return cv2.imdecode(arr, cv2.IMREAD_COLOR)


def _decode_base64_image(raw_image: str) -> np.ndarray | None:
    if not isinstance(raw_image, str) or not raw_image.strip():
        return None
    payload = raw_image.strip()
    if "," in payload and payload.lower().startswith("data:"):
        payload = payload.split(",", 1)[1]
    try:
        raw_bytes = base64.b64decode(payload, validate=True)
    except (binascii.Error, ValueError):
        return None
    return _decode_raw_bytes(raw_bytes)


def _encode_jpeg_data_url(frame: np.ndarray) -> str | None:
    ok, buf = cv2.imencode(".jpg", frame, [int(cv2.IMWRITE_JPEG_QUALITY), 85])
    if not ok:
        return None
    encoded = base64.b64encode(buf.tobytes()).decode("ascii")
    return f"data:image/jpeg;base64,{encoded}"


@live_bp.route("", methods=["GET"])
@login_required
@active_user_required
def index():
    return render_template(
        "live_prediction.html",
        default_confidence=current_app.config["CONFIDENCE_THRESHOLD"],
        default_iou=current_app.config["IOU_THRESHOLD"],
    )


@live_bp.route("/frame", methods=["POST"])
@login_required
@active_user_required
def process_frame():
    t0 = time.perf_counter()
    content_type = (request.content_type or "").lower()

    if content_type.startswith("image/"):
        frame = _decode_raw_bytes(request.get_data())
        if frame is None:
            return jsonify({"success": False, "error": "Invalid or empty image frame."}), 400
        conf_threshold = _parse_threshold(
            request.args.get("confidence"), current_app.config["CONFIDENCE_THRESHOLD"]
        )
        iou_threshold = _parse_threshold(
            request.args.get("iou"), current_app.config["IOU_THRESHOLD"]
        )
        imgsz = _parse_imgsz(request.args.get("imgsz"), default=256)
        save_snapshot = _parse_bool(request.args.get("save"), default=False)
        include_annotated = _parse_bool(request.args.get("include_annotated"), default=False) or save_snapshot
    else:
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            return jsonify({"success": False, "error": "Invalid JSON payload."}), 400
        frame = _decode_base64_image(data.get("image", ""))
        if frame is None:
            return jsonify({"success": False, "error": "Invalid or empty image frame."}), 400
        conf_threshold = _parse_threshold(
            data.get("confidence"), current_app.config["CONFIDENCE_THRESHOLD"]
        )
        iou_threshold = _parse_threshold(
            data.get("iou"), current_app.config["IOU_THRESHOLD"]
        )
        imgsz = _parse_imgsz(data.get("imgsz"), default=256)
        save_snapshot = bool(data.get("save", False))
        include_annotated = bool(data.get("include_annotated", True)) or save_snapshot

    frame_height, frame_width = frame.shape[:2]
    _configure_cpu_threads()

    try:
        model = get_model_service().model
        with torch.inference_mode():
            raw = model.predict(
                source=frame,
                imgsz=imgsz,
                conf=conf_threshold,
                iou=iou_threshold,
                max_det=20,
                verbose=False,
            )
    except FileNotFoundError as exc:
        log.error("Model missing during live frame inference: %s", exc)
        return jsonify({"success": False, "error": str(exc)}), 500
    except Exception as exc:
        log.exception("Live frame inference failed")
        return jsonify({"success": False, "error": f"Inference failed: {exc}"}), 500

    detections: list[dict] = []
    if raw and len(raw) > 0:
        r = raw[0]
        boxes = getattr(r, "boxes", None)
        names = getattr(r, "names", {}) or {}
        if boxes is not None and len(boxes) > 0:
            xyxy = boxes.xyxy.cpu().numpy()
            confs = boxes.conf.cpu().numpy()
            clses = boxes.cls.cpu().numpy().astype(int)
            for box, conf, cls_id in zip(xyxy, confs, clses):
                raw_name = names.get(int(cls_id), f"class_{cls_id}")
                detections.append({
                    "class_name": _class_bucket(raw_name),
                    "confidence": round(float(conf), 4),
                    "x1": int(box[0]),
                    "y1": int(box[1]),
                    "x2": int(box[2]),
                    "y2": int(box[3]),
                })

    helmet_count = sum(1 for d in detections if d["class_name"] == CLASS_WITH_HELMET)
    no_helmet_count = sum(1 for d in detections if d["class_name"] == CLASS_WITHOUT_HELMET)
    licence_count = sum(1 for d in detections if d["class_name"] == CLASS_LICENCE)
    total_detections = len(detections)
    avg_confidence = (
        float(np.mean([d["confidence"] for d in detections])) if detections else 0.0
    )

    annotated_url: str | None = None
    annotated: np.ndarray | None = None
    if include_annotated:
        annotated = _draw_annotations(frame, detections)
        annotated_url = _encode_jpeg_data_url(annotated)
        if annotated_url is None:
            return jsonify({"success": False, "error": "Could not encode annotated frame."}), 500

    elapsed = round(time.perf_counter() - t0, 3)
    prediction_id: int | None = None

    if save_snapshot:
        assert annotated is not None
        uid = uuid4().hex
        orig_name = f"live_{uid}.jpg"
        proc_name = f"processed_live_{uid}.jpg"
        orig_path = Path(current_app.config["UPLOAD_ORIGINALS"]) / orig_name
        proc_path = Path(current_app.config["UPLOAD_PROCESSED"]) / proc_name
        orig_path.parent.mkdir(parents=True, exist_ok=True)
        proc_path.parent.mkdir(parents=True, exist_ok=True)

        cv2.imwrite(str(orig_path), frame)
        cv2.imwrite(str(proc_path), annotated)

        stamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
        prediction = Prediction(
            user_id=current_user.id,
            original_filename=f"live_capture_{stamp}.jpg",
            processed_filename=proc_name,
            media_type="image",
            helmet_count=helmet_count,
            no_helmet_count=no_helmet_count,
            licence_count=licence_count,
            total_detections=total_detections,
            average_confidence=avg_confidence,
            processing_time=elapsed,
        )
        db.session.add(prediction)
        db.session.flush()
        db.session.add_all([
            Detection(
                prediction_id=prediction.id,
                class_name=det["class_name"],
                confidence=det["confidence"],
                x1=det["x1"],
                y1=det["y1"],
                x2=det["x2"],
                y2=det["y2"],
            )
            for det in detections
        ])
        db.session.commit()
        prediction_id = prediction.id

    return jsonify({
        "success": True,
        "annotated": annotated_url,
        "detections": detections,
        "frame_width": frame_width,
        "frame_height": frame_height,
        "counts": {
            CLASS_WITH_HELMET: helmet_count,
            CLASS_WITHOUT_HELMET: no_helmet_count,
            CLASS_LICENCE: licence_count,
            "total": total_detections,
        },
        "confidence": round(avg_confidence, 4),
        "processing_time": elapsed,
        "prediction_id": prediction_id,
    })
