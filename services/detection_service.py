"""
services/detection_service.py — Image inference.

Contract:
    detect_image(image_path, output_path, conf_threshold) -> dict

Returns dict with these keys (stable — history/analytics/reports depend on it):
    {
        "success": bool,
        "error": str | None,
        "media_type": "image",
        "helmet_count": int,
        "no_helmet_count": int,
        "licence_count": int,
        "total_detections": int,
        "average_confidence": float,
        "processing_time": float,          # seconds
        "detections": [
            {"class_name": str, "confidence": float,
             "x1": int, "y1": int, "x2": int, "y2": int},
            ...
        ],
        "processed_path": str,
        "image_width": int,
        "image_height": int,
    }
"""
from __future__ import annotations

import logging
import time
from pathlib import Path
from typing import Any

import cv2
import numpy as np

from services.model_service import get_model_service
from utils.constants import (
    CLASS_WITH_HELMET, CLASS_WITHOUT_HELMET, CLASS_LICENCE, CLASS_COLORS,
)

log = logging.getLogger(__name__)


# ── Class-name normalisation ───────────────────────────────────────
def _class_bucket(name: str) -> str:
    """
    Map any model-output string to one of our three canonical buckets.
    Handles case differences, 'license' vs 'licence', 'no helmet', etc.
    Unknown → returns the raw name (counted under 'other').
    """
    n = name.strip().lower().replace("_", " ").replace("-", " ")
    if "helmet" in n and ("no" in n or "without" in n):
        return CLASS_WITHOUT_HELMET
    if "helmet" in n:
        return CLASS_WITH_HELMET
    if "licen" in n:  # licence / license
        return CLASS_LICENCE
    return name  # unknown — kept as-is


# ── Drawing ────────────────────────────────────────────────────────
def _draw_annotations(image: np.ndarray, detections: list[dict]) -> np.ndarray:
    """Draw boxes + labels on a copy of the image."""
    out = image.copy()
    h, w = out.shape[:2]
    thickness = max(2, int(min(h, w) / 400))
    font_scale = max(0.5, min(h, w) / 900)
    font = cv2.FONT_HERSHEY_SIMPLEX

    for d in detections:
        color_hex = CLASS_COLORS.get(d["class_name"], "#f59e0b")
        # hex → BGR
        color = tuple(int(color_hex[i:i+2], 16) for i in (5, 3, 1))
        x1, y1, x2, y2 = d["x1"], d["y1"], d["x2"], d["y2"]

        cv2.rectangle(out, (x1, y1), (x2, y2), color, thickness)

        label = f'{d["class_name"]} {d["confidence"]*100:.1f}%'
        (tw, th), _ = cv2.getTextSize(label, font, font_scale, thickness)
        # label background
        cv2.rectangle(out, (x1, y1 - th - 10), (x1 + tw + 8, y1), color, -1)
        cv2.putText(
            out, label, (x1 + 4, y1 - 6),
            font, font_scale, (255, 255, 255), thickness, cv2.LINE_AA,
        )
    return out


# ── Main entry point ───────────────────────────────────────────────
def detect_image(
    image_path: str,
    output_path: str,
    conf_threshold: float = 0.25,
    iou_threshold: float = 0.45,
) -> dict:
    """
    Run YOLO inference on a single image.
    Always writes an annotated output (even if zero detections, so the user
    sees the original with no boxes — never a blank page).
    """
    t0 = time.perf_counter()
    result = {
        "success": False,
        "error": None,
        "media_type": "image",
        "helmet_count": 0,
        "no_helmet_count": 0,
        "licence_count": 0,
        "total_detections": 0,
        "average_confidence": 0.0,
        "processing_time": 0.0,
        "detections": [],
        "processed_path": None,
        "image_width": 0,
        "image_height": 0,
    }

    try:
        # 1. Read image
        img = cv2.imread(image_path)
        if img is None:
            result["error"] = "Could not read image (corrupt or unsupported format)."
            return result
        result["image_width"], result["image_height"] = img.shape[1], img.shape[0]

        # 2. Inference
        svc = get_model_service()
        model = svc.model  # may raise if file missing
        raw = model.predict(
            source=image_path,
            conf=conf_threshold,
            iou=iou_threshold,
            verbose=False,
        )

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
                    bucket = _class_bucket(raw_name)
                    detections.append({
                        "class_name": bucket,
                        "confidence": float(conf),
                        "x1": int(box[0]), "y1": int(box[1]),
                        "x2": int(box[2]), "y2": int(box[3]),
                    })

        # 3. Aggregate
        result["detections"] = detections
        result["total_detections"] = len(detections)
        result["helmet_count"] = sum(
            1 for d in detections if d["class_name"] == CLASS_WITH_HELMET)
        result["no_helmet_count"] = sum(
            1 for d in detections if d["class_name"] == CLASS_WITHOUT_HELMET)
        result["licence_count"] = sum(
            1 for d in detections if d["class_name"] == CLASS_LICENCE)
        if detections:
            result["average_confidence"] = float(
                np.mean([d["confidence"] for d in detections]))

        # 4. Annotate + save
        annotated = _draw_annotations(img, detections)
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
        ok = cv2.imwrite(output_path, annotated)
        if not ok:
            result["error"] = "Could not write processed image."
            return result
        result["processed_path"] = output_path

        result["success"] = True
        return result

    except FileNotFoundError as e:
        result["error"] = str(e)
        log.error("Model missing: %s", e)
        return result
    except Exception as e:
        result["error"] = f"Inference failed: {e}"
        log.exception("Image detection failed")
        return result
    finally:
        result["processing_time"] = round(time.perf_counter() - t0, 3)