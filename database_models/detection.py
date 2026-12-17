"""
Detection model — one row per bounding box produced by the YOLO model.
"""
from database_models import db


class Detection(db.Model):
    __tablename__ = "detections"

    id = db.Column(db.Integer, primary_key=True)
    prediction_id = db.Column(
        db.Integer,
        db.ForeignKey("predictions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    class_name = db.Column(db.String(64), nullable=False, index=True)
    confidence = db.Column(db.Float, nullable=False)

    x1 = db.Column(db.Integer, nullable=False)
    y1 = db.Column(db.Integer, nullable=False)
    x2 = db.Column(db.Integer, nullable=False)
    y2 = db.Column(db.Integer, nullable=False)

    prediction = db.relationship("Prediction", back_populates="detections")

    def __repr__(self):
        return (f"<Detection {self.id} {self.class_name} "
                f"conf={self.confidence:.2f} pred={self.prediction_id}>")

    def to_dict(self):
        return {
            "id": self.id,
            "class_name": self.class_name,
            "confidence": round(self.confidence, 4),
            "bbox": [self.x1, self.y1, self.x2, self.y2],
        }