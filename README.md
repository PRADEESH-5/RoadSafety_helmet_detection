# RoadSafetyAI — Road Safety Detection System

A Flask + Ultralytics YOLO academic web application for detecting helmet compliance and licence plates in images and videos (`With Helmet`, `Without Helmet`, `licence`), storing prediction histories, visualizing analytics, and exporting PDF, Excel (`.xlsx`), and CSV reports.

## Features

- **Authentication & RBAC**: Registration, login/logout, profile & password management, and role-based access control (`USER` / `ADMIN`).
- **Image & Video Detection**: Upload JPG, PNG, BMP, WebP images or MP4, AVI, MOV, MKV, WebM videos with configurable confidence, IoU threshold, and video frame stride.
- **History & Inspection**: Paginated prediction history with media type filters, annotated media preview, per-object bounding boxes, and record deletion.
- **Analytics**: Summary metrics, class distribution, and 30-day activity via `/analytics` and `/analytics/api`.
- **Report Exports**: Download per-prediction or account-wide summaries in PDF, Excel (`.xlsx`), or CSV format.
- **Admin Dashboard**: System metrics, YOLO model health/metadata inspection, and user role/activation management.

## Project Structure

- `app.py` — Flask application factory and blueprint registration
- `config.py` — `DevelopmentConfig`, `TestingConfig`, `ProductionConfig`
- `database_models/` — SQLAlchemy models (`User`, `Prediction`, `Detection`, `ModelInformation`)
- `routes/` — Flask blueprints (`auth`, `main`, `prediction`, `history`, `analytics`, `profile`, `reports`, `admin`)
- `services/` — Model singleton, image/video inference, analytics, and report generation
- `utils/` — Constants, decorators, validators, and helpers
- `templates/` & `static/` — Jinja2 templates, CSS, and client-side JavaScript
- `scripts/` — CLI utilities for model verification, DB initialization, admin creation, and detection tests
- `tests/` — Pytest suite

## Documentation

- [Setup & Installation Guide](USER_SETUP.md)
- [User & Administrator Manual](USER_MANUAL.md)
- [Project Abstract](PROJECT_ABSTRACT.md)

## Setup

1. Activate the virtual environment and install dependencies (if not already done):
   ```powershell
   .\venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```

2. Create `.env` from `.env.example` and set secure `SECRET_KEY` and `WTF_CSRF_SECRET_KEY` values:
   ```powershell
   Copy-Item .env.example .env
   ```

3. Verify the YOLO model and initialize the SQLite database:
   ```powershell
   python -m scripts.verify_model
   python -m scripts.initialize_db
   python -m scripts.test_detection --health
   ```

4. Optionally create an administrator account:
   ```powershell
   python -m scripts.create_admin
   ```

5. Run the development server:
   ```powershell
   python app.py
   ```

## Testing

Run the full test suite with:
```powershell
pytest -v
```
