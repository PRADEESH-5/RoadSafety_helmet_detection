"""
scripts/initialize_db.py — One-time DB bootstrap.

Usage (from project root):
    python -m scripts.initialize_db

Creates:
    • All tables (users, predictions, detections, model_information)
    • Ensures upload/report directories exist
    • Seeds model_information from models/model_metadata.json if present
"""
import json
import os
import sys
from pathlib import Path

# Allow imports from project root
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import create_app
from database_models import db, ModelInformation
from utils.helpers import ensure_directories


def main():
    app = create_app("development")
    with app.app_context():
        # 1. Ensure directories
        ensure_directories(
            app.config["UPLOAD_ORIGINALS"],
            app.config["UPLOAD_PROCESSED"],
            app.config["REPORT_PDF_DIR"],
            app.config["REPORT_EXCEL_DIR"],
            app.config["REPORT_CSV_DIR"],
            app.config["LOG_DIR"],
            str(Path(app.config["BASE_DIR"]) / "database"),
        )
        print("[OK] Directories created.")

        # 2. Create tables
        db.create_all()
        print("[OK] Tables created (or already exist):", 
              ", ".join(sorted(db.metadata.tables.keys())))

        # 3. Seed model_information (idempotent — only if missing)
        if ModelInformation.query.count() == 0:
            metadata_path = Path(app.config["MODEL_METADATA_PATH"])
            payload = {}
            if metadata_path.exists():
                try:
                    payload = json.loads(metadata_path.read_text(encoding="utf-8"))
                    print(f"[OK] Loaded metadata from {metadata_path.name}")
                except json.JSONDecodeError as e:
                    print(f"[WARN] Could not parse metadata JSON: {e}")

            info = ModelInformation(
                model_name=payload.get("model_name", "YOLO Road Safety Model"),
                model_version=payload.get("model_version"),
                training_epochs=payload.get("training_epochs"),
                image_size=payload.get("image_size"),
                model_path=app.config["MODEL_PATH"],
                precision=payload.get("precision"),
                recall=payload.get("recall"),
                map50=payload.get("map50"),
                map50_95=payload.get("map50_95"),
            )
            info.classes = payload.get("classes", ["With Helmet", "Without Helmet", "licence"])
            info.confusion_matrix = payload.get("confusion_matrix")
            db.session.add(info)
            db.session.commit()
            print("[OK] model_information seeded.")
        else:
            print("[OK] model_information already exists — skipping seed.")

        print("\nDatabase initialized successfully.")
        print(f"Location: {app.config['SQLALCHEMY_DATABASE_URI']}")


if __name__ == "__main__":
    main()