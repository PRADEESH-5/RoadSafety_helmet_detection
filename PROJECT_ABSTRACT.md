# Project Abstract

**Title:** RoadSafetyAI: Automated Helmet Compliance Detection System Using YOLO and Flask

## Abstract

Road traffic injuries involving two-wheeler riders remain a major public safety concern, with lack of protective helmet usage significantly increasing fatality and severe head-injury rates. Manual enforcement through traffic surveillance feeds is labor-intensive, error-prone, and difficult to scale in real time. **RoadSafetyAI** is a full-stack, AI-assisted road safety monitoring web application designed to automate helmet compliance verification across static images, recorded videos, and live webcam streams.

The core object-detection pipeline is powered by a custom-trained Ultralytics YOLO detection model (`yolo26n.pt`, input resolution `640×640`, trained for `30` epochs) that identifies two target classes: **`With Helmet`** and **`Without Helmet`**. On validation evaluation, the trained model achieved a recall of **94.05%**, **mAP@50 of 50.86%**, precision of **49.22%**, and **mAP@50–95 of 33.93%**. A thread-safe singleton model service loads `models/best.pt` once and serves inference across three processing modes: single-image detection (`cv2` bounding-box annotation), frame-strided video processing, and synchronous live webcam inference with smooth 30–60 FPS client rendering, adaptive latency throttling, and one-click snapshot persistence.

The web platform is built with **Flask 3.0.3**, **SQLAlchemy**, and **SQLite**, following a modular blueprint architecture (`auth`, `main`, `prediction`, `live`, `history`, `analytics`, `profile`, `reports`, and `admin`). Security and multi-user isolation are enforced via **Flask-Login**, **PBKDF2-SHA256** password hashing, route-level role-based access control (`USER` and `ADMIN`), and ownership verification on all stored media and prediction records. Every inference run persists summary counts, confidence scores, processing duration, and per-object bounding-box coordinates (`x1, y1, x2, y2`) across four relational tables (`users`, `predictions`, `detections`, and `model_information`).

To support operational auditing and academic reporting, the application provides an interactive analytics dashboard tracking helmet compliance rates, class distributions, and 30-day detection activity, alongside automated export pipelines that generate structured **PDF** (ReportLab), **Excel `.xlsx`** (OpenPyXL), and **CSV** reports for individual predictions or complete user histories. Verified by an automated **24-test Pytest suite**, RoadSafetyAI demonstrates a practical, extensible, and user-friendly framework for AI-driven traffic safety enforcement and compliance analytics.

---

## Key Technical Summary

| Component | Implementation Details |
| :--- | :--- |
| **Deep Learning Model** | Ultralytics YOLO (`yolo26n.pt`), `640×640` input size, 30 training epochs (`Helmet_Improved`) |
| **Detection Classes** | `With Helmet`, `Without Helmet` |
| **Validation Metrics** | Recall: `0.9405` · mAP@50: `0.5086` · Precision: `0.4922` · mAP@50–95: `0.3393` |
| **Backend Stack** | Python 3.11, Flask 3.0.3, Flask-SQLAlchemy, Flask-Login, PyTorch 2.3.1, OpenCV 4.10 |
| **Database Schema** | SQLite (`users`, `predictions`, `detections`, `model_information`) |
| **Inference Modes** | Image upload (`JPG/PNG/BMP/WebP`), Video upload (`MP4/AVI/MOV/MKV/WebM`), Live Webcam (~15 FPS adaptive) |
| **Reporting & Analytics** | Interactive compliance dashboard + PDF (`ReportLab`), Excel (`OpenPyXL`), and CSV exports |
| **Verification** | Automated `pytest` suite (`24 passed`) covering auth/RBAC, DB cascades, inference, live frames, and reports |
