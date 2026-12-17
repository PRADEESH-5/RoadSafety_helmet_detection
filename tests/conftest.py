from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np
import pytest

from app import create_app
from database_models import Detection, Prediction, User, db
from utils.constants import (
    CLASS_LICENCE,
    CLASS_WITH_HELMET,
    CLASS_WITHOUT_HELMET,
    ROLE_ADMIN,
    ROLE_USER,
)


@pytest.fixture
def flask_app(tmp_path: Path):
    application = create_app("testing")
    application.config.update(
        UPLOAD_ORIGINALS=str(tmp_path / "uploads" / "originals"),
        UPLOAD_PROCESSED=str(tmp_path / "uploads" / "processed"),
        REPORT_PDF_DIR=str(tmp_path / "reports" / "pdf"),
        REPORT_EXCEL_DIR=str(tmp_path / "reports" / "excel"),
        REPORT_CSV_DIR=str(tmp_path / "reports" / "csv"),
        LOG_DIR=str(tmp_path / "logs"),
    )
    for key in (
        "UPLOAD_ORIGINALS",
        "UPLOAD_PROCESSED",
        "REPORT_PDF_DIR",
        "REPORT_EXCEL_DIR",
        "REPORT_CSV_DIR",
        "LOG_DIR",
    ):
        Path(application.config[key]).mkdir(parents=True, exist_ok=True)

    with application.app_context():
        db.create_all()

    yield application

    with application.app_context():
        db.session.remove()
        db.drop_all()


@pytest.fixture
def client(flask_app):
    return flask_app.test_client()


def _create_user(app, full_name: str, email: str, phone: str, password: str, role: str) -> User:
    with app.app_context():
        user = User(
            full_name=full_name,
            email=email,
            phone=phone,
            role=role,
        )
        user.set_password(password)
        user.is_active = True
        db.session.add(user)
        db.session.commit()
        db.session.refresh(user)
        db.session.expunge(user)
        return user


@pytest.fixture
def regular_user(flask_app):
    return _create_user(
        flask_app,
        full_name="Alice Rider",
        email="alice@example.com",
        phone="1234567890",
        password="StrongPass!1",
        role=ROLE_USER,
    )


@pytest.fixture
def other_user(flask_app):
    return _create_user(
        flask_app,
        full_name="Bob Rider",
        email="bob@example.com",
        phone="0987654321",
        password="StrongPass!2",
        role=ROLE_USER,
    )


@pytest.fixture
def admin_user(flask_app):
    return _create_user(
        flask_app,
        full_name="Admin User",
        email="admin@example.com",
        phone="5551234567",
        password="AdminStrong!123",
        role=ROLE_ADMIN,
    )


def _login(client, email: str, password: str):
    return client.post(
        "/auth/login",
        data={"email": email, "password": password},
        follow_redirects=False,
    )


@pytest.fixture
def logged_in_client(flask_app, regular_user):
    c = flask_app.test_client()
    _login(c, regular_user.email, "StrongPass!1")
    return c


@pytest.fixture
def admin_client(flask_app, admin_user):
    c = flask_app.test_client()
    _login(c, admin_user.email, "AdminStrong!123")
    return c


@pytest.fixture
def sample_image_bytes() -> bytes:
    img = np.zeros((120, 160, 3), dtype=np.uint8)
    img[:, :] = (40, 120, 200)
    ok, buf = cv2.imencode(".jpg", img)
    assert ok
    return buf.tobytes()


@pytest.fixture
def sample_prediction(flask_app, regular_user, sample_image_bytes):
    processed_name = "processed_sample.jpg"
    processed_path = Path(flask_app.config["UPLOAD_PROCESSED"]) / processed_name
    processed_path.write_bytes(sample_image_bytes)

    with flask_app.app_context():
        prediction = Prediction(
            user_id=regular_user.id,
            original_filename="rider.jpg",
            processed_filename=processed_name,
            media_type="image",
            helmet_count=2,
            no_helmet_count=1,
            licence_count=1,
            total_detections=4,
            average_confidence=0.875,
            processing_time=0.42,
        )
        db.session.add(prediction)
        db.session.flush()
        db.session.add_all([
            Detection(
                prediction_id=prediction.id,
                class_name=CLASS_WITH_HELMET,
                confidence=0.92,
                x1=10,
                y1=10,
                x2=50,
                y2=50,
            ),
            Detection(
                prediction_id=prediction.id,
                class_name=CLASS_WITHOUT_HELMET,
                confidence=0.85,
                x1=60,
                y1=15,
                x2=95,
                y2=55,
            ),
            Detection(
                prediction_id=prediction.id,
                class_name=CLASS_LICENCE,
                confidence=0.86,
                x1=20,
                y1=70,
                x2=80,
                y2=95,
            ),
        ])
        db.session.commit()
        db.session.refresh(prediction)
        db.session.expunge(prediction)
        return prediction
