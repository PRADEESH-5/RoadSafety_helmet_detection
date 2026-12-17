"""
Prediction model — one row per inference run.
Deleting a Prediction cascades to its Detections (DB + ORM level).
"""
from datetime import datetime
from database_models import db


class Prediction(db.Model):
    __tablename__ = "predictions"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    original_filename = db.Column(db.String(255), nullable=False)
    processed_filename = db.Column(db.String(255), nullable=True)
    media_type = db.Column(db.String(20), nullable=False)  # "image" | "video"

    helmet_count = db.Column(db.Integer, nullable=False, default=0)
    no_helmet_count = db.Column(db.Integer, nullable=False, default=0)
    licence_count = db.Column(db.Integer, nullable=False, default=0)
    total_detections = db.Column(db.Integer, nullable=False, default=0)
    average_confidence = db.Column(db.Float, nullable=False, default=0.0)

    processing_time = db.Column(db.Float, nullable=False, default=0.0)  # seconds
    created_at = db.Column(
        db.DateTime, nullable=False, default=datetime.utcnow, index=True)

    # ── Relationships ─────────────────────────────────────────────
    user = db.relationship("User", back_populates="predictions")
    detections = db.relationship(
        "Detection",
        back_populates="prediction",
        cascade="all, delete-orphan",
        passive_deletes=True,
        lazy="selectin",  # batch-loads detections; avoids N+1 on history view
    )

    # ── Representation ────────────────────────────────────────────
    def __repr__(self):
        return (f"<Prediction {self.id} user={self.user_id} "
                f"type={self.media_type} dets={self.total_detections}>")

    def to_dict(self):
        return {
            "id": self.id,
            "user_id": self.user_id,
            "original_filename": self.original_filename,
            "processed_filename": self.processed_filename,
            "media_type": self.media_type,
            "helmet_count": self.helmet_count,
            "no_helmet_count": self.no_helmet_count,
            "licence_count": self.licence_count,
            "total_detections": self.total_detections,
            "average_confidence": round(self.average_confidence, 4),
            "processing_time": round(self.processing_time, 3),
            "created_at": self.created_at.isoformat(),
        }