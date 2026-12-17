"""
services/video_service.py — Video inference.

Approach:
    • Sample every `frame_stride` frames (default 2 — for speed).
    • Run YOLO on sampled frames only.
    • Draw annotations on every frame (interpolating last-known boxes).
    • Write output with cv2.VideoWriter (mp4v codec).
    • Aggregate detections: we record the PEAK count per class across the video
      (a video with 5 helmet frames and 2 no-helmet frames is "5 helmets, 2 no-helmets").

Trade-off: sampling trades temporal accuracy for speed. If your videos are
short (< 30s), you can set frame_stride=1 for full coverage.
"""
from __future__ import annotations

import logging
import time
from pathlib import Path

import cv2
import numpy as np

from services.detection_service import _class_bucket, _draw_annotations
from services.model_service import get_model_service
from utils.constants import (
    CLASS_WITH_HELMET, CLASS_WITHOUT_HELMET, CLASS_LICENCE,
)

log = logging.getLogger(__name__)


def detect_video(
    video_path: str,
    output_path: str,
    conf_threshold: float = 0.25,
    iou_threshold: float = 0.45,
    frame_stride: int = 2,
) -> dict:
    """
    Same return shape as detect_image, plus:
        "frames_processed": int
        "frames_total": int
    """
    t0 = time.perf_counter()
    result = {
        "success": False,
        "error": None,
        "media_type": "video",
        "helmet_count": 0,
        "no_helmet_count": 0,
        "licence_count": 0,
        "total_detections": 0,
        "average_confidence": 0.0,
        "processing_time": 0.0,
        "detections": [],
        "processed_path": None,
        "frames_processed": 0,
        "frames_total": 0,
        "image_width": 0,
        "image_height": 0,
    }

    cap = None
    writer = None
    try:
        cap = cv2.VideoCapture(video_path)
        if not cap.isOpened():
            result["error"] = "Could not open video file."
            return result

        fps = cap.get(cv2.CAP_PROP_FPS) or 25.0
        width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        result["frames_total"] = total
        result["image_width"], result["image_height"] = width, height

        if width == 0 or height == 0:
            result["error"] = "Video has invalid dimensions."
            return result

        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
        # mp4v is the most portable codec on Windows/macOS/Linux
        fourcc = cv2.VideoWriter_fourcc(*"mp4v")
        writer = cv2.VideoWriter(output_path, fourcc, fps, (width, height))
        if not writer.isOpened():
            result["error"] = "Could not open video writer (codec issue)."
            return result

        svc = get_model_service()
        model = svc.model

        # Aggregate per-class counts (peak per frame) and all detections across video
        peak_helmet = 0
        peak_no_helmet = 0
        peak_licence = 0
        all_detections: list[dict] = []

        frame_idx = 0
        last_boxes: list[dict] = []  # boxes to draw on non-sampled frames

        while True:
            ret, frame = cap.read()
            if not ret:
                break

            if frame_idx % frame_stride == 0:
                raw = model.predict(
                    source=frame,
                    conf=conf_threshold,
                    iou=iou_threshold,
                    verbose=False,
                )
                frame_dets: list[dict] = []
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
                            frame_dets.append({
                                "class_name": _class_bucket(raw_name),
                                "confidence": float(conf),
                                "x1": int(box[0]), "y1": int(box[1]),
                                "x2": int(box[2]), "y2": int(box[3]),
                            })
                last_boxes = frame_dets
                all_detections.extend(frame_dets)
                result["frames_processed"] += 1

                # update peaks
                peak_helmet = max(peak_helmet, sum(
                    1 for d in frame_dets if d["class_name"] == CLASS_WITH_HELMET))
                peak_no_helmet = max(peak_no_helmet, sum(
                    1 for d in frame_dets if d["class_name"] == CLASS_WITHOUT_HELMET))
                peak_licence = max(peak_licence, sum(
                    1 for d in frame_dets if d["class_name"] == CLASS_LICENCE))

            # Draw on every frame
            annotated = _draw_annotations(frame, last_boxes)
            writer.write(annotated)
            frame_idx += 1

        # Finalise
        result["helmet_count"] = peak_helmet
        result["no_helmet_count"] = peak_no_helmet
        result["licence_count"] = peak_licence
        result["total_detections"] = len(all_detections)
        if all_detections:
            result["average_confidence"] = float(
                np.mean([d["confidence"] for d in all_detections]))
        result["detections"] = all_detections
        result["processed_path"] = output_path
        result["success"] = True
        return result

    except FileNotFoundError as e:
        result["error"] = str(e)
        log.error("Model missing during video inference: %s", e)
        return result
    except Exception as e:
        result["error"] = f"Video inference failed: {e}"
        log.exception("Video detection error")
        return result
    finally:
        if cap is not None:
            cap.release()
        if writer is not None:
            writer.release()
        result["processing_time"] = round(time.perf_counter() - t0, 3)