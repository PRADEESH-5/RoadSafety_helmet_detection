"""
ModelInformation model — single-row metadata about the deployed YOLO model.

Populated by scripts/initialize_db.py from models/model_metadata.json.
Displayed on the admin dashboard's "Model Info" panel.
"""
import json
from datetime import datetime
from database_models import db


class ModelInformation(db.Model):
    __tablename__ = "model_information"

    id = db.Column(db.Integer, primary_key=True)
    model_name = db.Column(db.String(120), nullable=False)
    model_version = db.Column(db.String(64), nullable=True)
    training_epochs = db.Column(db.Integer, nullable=True)
    image_size = db.Column(db.Integer, nullable=True)
    classes_json = db.Column(db.Text, nullable=False, default="[]")

    model_path = db.Column(db.String(255), nullable=False)

    # Metrics (nullable — "Not available" if your .pkl lacked them)
    precision = db.Column(db.Float, nullable=True)
    recall = db.Column(db.Float, nullable=True)
    map50 = db.Column(db.Float, nullable=True)
    map50_95 = db.Column(db.Float, nullable=True)

    confusion_matrix_json = db.Column(db.Text, nullable=True)

    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    # ── Convenience accessors ─────────────────────────────────────
    @property
    def classes(self) -> list[str]:
        try:
            return json.loads(self.classes_json or "[]")
        except json.JSONDecodeError:
            return []

    @classes.setter
    def classes(self, value: list[str]) -> None:
        self.classes_json = json.dumps(value or [])

    @property
    def confusion_matrix(self):
        if not self.confusion_matrix_json:
            return None
        try:
            return json.loads(self.confusion_matrix_json)
        except json.JSONDecodeError:
            return None

    @confusion_matrix.setter
    def confusion_matrix(self, value) -> None:
        self.confusion_matrix_json = json.dumps(value) if value is not None else None

    def __repr__(self):
        return f"<ModelInformation {self.id} {self.model_name}>"