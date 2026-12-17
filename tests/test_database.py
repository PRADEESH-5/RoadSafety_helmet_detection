import pytest

from database_models import Detection, ModelInformation, Prediction, User, db
from utils.constants import CLASS_WITH_HELMET, ROLE_ADMIN, ROLE_USER


def test_user_password_hashing_and_flags(flask_app):
    with flask_app.app_context():
        user = User(
            full_name="Test Rider",
            email="rider@example.com",
            phone="1234567890",
            role=ROLE_USER,
        )
        user.set_password("SecurePass!9")
        db.session.add(user)
        db.session.commit()

        assert user.check_password("SecurePass!9") is True
        assert user.check_password("WrongPass!9") is False
        assert user.password_hash != "SecurePass!9"
        assert user.is_active is True
        assert user.is_admin is False

        user.is_active = False
        assert user.is_active is False

        user.role = ROLE_ADMIN
        assert user.is_admin is True
        assert user.to_dict()["email"] == "rider@example.com"


def test_user_short_password_rejected(flask_app):
    with flask_app.app_context():
        user = User(full_name="Short", email="short@example.com", phone="1234567")
        with pytest.raises(ValueError):
            user.set_password("short")


def test_prediction_detection_cascade_delete(flask_app, sample_prediction):
    with flask_app.app_context():
        pred = db.session.get(Prediction, sample_prediction.id)
        assert Detection.query.filter_by(prediction_id=pred.id).count() == 3

        db.session.delete(pred)
        db.session.commit()

        assert db.session.get(Prediction, sample_prediction.id) is None
        assert Detection.query.filter_by(prediction_id=sample_prediction.id).count() == 0


def test_model_information_json_properties(flask_app):
    with flask_app.app_context():
        info = ModelInformation(
            model_name="YOLO Road Safety",
            model_version="1.0",
            training_epochs=10,
            image_size=640,
            model_path="models/best.pt",
        )
        info.classes = [CLASS_WITH_HELMET, "Without Helmet", "licence"]
        info.confusion_matrix = [[5, 0], [1, 4]]
        db.session.add(info)
        db.session.commit()

        loaded = db.session.get(ModelInformation, info.id)
        assert loaded.classes == [CLASS_WITH_HELMET, "Without Helmet", "licence"]
        assert loaded.confusion_matrix == [[5, 0], [1, 4]]
