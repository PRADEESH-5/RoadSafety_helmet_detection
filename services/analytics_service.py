"""Aggregated analytics helpers used by dashboards and report views."""
from __future__ import annotations

from datetime import datetime, timedelta
from sqlalchemy import func

from database_models import Prediction


def get_analytics_summary(user_id: int | None = None) -> dict:
    query = Prediction.query
    if user_id is not None:
        query = query.filter(Prediction.user_id == user_id)

    row = query.with_entities(
        func.count(Prediction.id),
        func.coalesce(func.sum(Prediction.total_detections), 0),
        func.coalesce(func.sum(Prediction.helmet_count), 0),
        func.coalesce(func.sum(Prediction.no_helmet_count), 0),
        func.coalesce(func.sum(Prediction.licence_count), 0),
        func.avg(Prediction.average_confidence),
    ).first()

    return {
        "total_predictions": int(row[0] or 0),
        "total_detections": int(row[1] or 0),
        "helmet_count": int(row[2] or 0),
        "no_helmet_count": int(row[3] or 0),
        "licence_count": int(row[4] or 0),
        "average_confidence": float(row[5] or 0),
    }


def get_daily_activity(days: int = 30, user_id: int | None = None) -> list[dict]:
    since = datetime.utcnow() - timedelta(days=max(1, days))
    query = Prediction.query.filter(Prediction.created_at >= since)
    if user_id is not None:
        query = query.filter(Prediction.user_id == user_id)

    rows = query.with_entities(
        func.date(Prediction.created_at).label("day"),
        func.count(Prediction.id),
        func.coalesce(func.sum(Prediction.total_detections), 0),
    ).group_by(func.date(Prediction.created_at)).order_by(
        func.date(Prediction.created_at)
    ).all()

    return [
        {"date": str(row[0]), "predictions": int(row[1]), "detections": int(row[2])}
        for row in rows
    ]


def get_class_distribution(user_id: int | None = None) -> dict[str, int]:
    summary = get_analytics_summary(user_id)
    return {
        "With Helmet": summary["helmet_count"],
        "Without Helmet": summary["no_helmet_count"],
        "licence": summary["licence_count"],
    }