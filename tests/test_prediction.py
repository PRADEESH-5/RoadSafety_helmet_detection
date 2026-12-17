import io
from pathlib import Path

from database_models import Prediction, db
from services.detection_service import detect_image
from utils.constants import CLASS_WITH_HELMET


def test_upload_page_renders(logged_in_client):
    res = logged_in_client.get("/predict")
    assert res.status_code == 200
    assert b"Run a detection" in res.data


def test_upload_rejects_unsupported_extension(logged_in_client):
    res = logged_in_client.post(
        "/predict",
        data={"media": (io.BytesIO(b"not an image"), "notes.txt")},
        content_type="multipart/form-data",
        follow_redirects=True,
    )
    assert res.status_code == 200
    assert b"supported image or video" in res.data


def test_upload_image_success_creates_prediction_and_serves_media(
    flask_app, logged_in_client, sample_image_bytes, monkeypatch
):
    def fake_detect_image(image_path, output_path, conf_threshold, iou_threshold):
        Path(output_path).write_bytes(sample_image_bytes)
        return {
            "success": True,
            "error": None,
            "media_type": "image",
            "helmet_count": 1,
            "no_helmet_count": 0,
            "licence_count": 0,
            "total_detections": 1,
            "average_confidence": 0.91,
            "processing_time": 0.12,
            "detections": [
                {
                    "class_name": CLASS_WITH_HELMET,
                    "confidence": 0.91,
                    "x1": 10,
                    "y1": 10,
                    "x2": 60,
                    "y2": 60,
                }
            ],
            "processed_path": output_path,
            "image_width": 160,
            "image_height": 120,
        }

    monkeypatch.setattr("routes.prediction_routes.detect_image", fake_detect_image)

    res = logged_in_client.post(
        "/predict",
        data={
            "media": (io.BytesIO(sample_image_bytes), "test_rider.jpg"),
            "confidence": "bad-number",
            "iou": "0.45",
        },
        content_type="multipart/form-data",
        follow_redirects=True,
    )
    assert res.status_code == 200
    assert b"Detection completed successfully." not in res.data
    assert b"test_rider.jpg" in res.data
    assert b"Detected objects (1)" in res.data

    with flask_app.app_context():
        pred = Prediction.query.filter_by(original_filename="test_rider.jpg").first()
        assert pred is not None
        assert pred.helmet_count == 1
        pred_id = pred.id

    media_res = logged_in_client.get(f"/history/{pred_id}/media")
    assert media_res.status_code == 200
    assert media_res.data == sample_image_bytes


def test_upload_failure_cleans_up_files(flask_app, logged_in_client, sample_image_bytes, monkeypatch):
    def failing_detect(*_args, **_kwargs):
        return {"success": False, "error": "Corrupt frame"}

    monkeypatch.setattr("routes.prediction_routes.detect_image", failing_detect)

    res = logged_in_client.post(
        "/predict",
        data={"media": (io.BytesIO(sample_image_bytes), "broken.jpg")},
        content_type="multipart/form-data",
        follow_redirects=True,
    )
    assert res.status_code == 200
    assert b"Corrupt frame" in res.data
    assert list(Path(flask_app.config["UPLOAD_ORIGINALS"]).iterdir()) == []


def test_history_ownership_filter_and_delete(flask_app, client, regular_user, other_user, admin_client, sample_prediction):
    # Other user cannot view, stream media, or delete regular_user's prediction
    client.post("/auth/login", data={"email": other_user.email, "password": "StrongPass!2"})
    assert client.get(f"/history/{sample_prediction.id}").status_code == 403
    assert client.get(f"/history/{sample_prediction.id}/media").status_code == 403
    assert client.post(f"/history/{sample_prediction.id}/delete").status_code == 403

    # User /history stays strictly scoped to own predictions; admin audits all via /admin/predictions
    user_list = admin_client.get("/history?media_type=image")
    assert user_list.status_code == 200
    assert b"rider.jpg" not in user_list.data

    list_res = admin_client.get("/admin/predictions?media_type=image")
    assert list_res.status_code == 200
    assert b"rider.jpg" in list_res.data

    processed_file = Path(flask_app.config["UPLOAD_PROCESSED"]) / sample_prediction.processed_filename
    assert processed_file.exists()

    del_res = admin_client.post(f"/history/{sample_prediction.id}/delete", follow_redirects=True)
    assert del_res.status_code == 200
    assert b"Prediction deleted." not in del_res.data
    with flask_app.app_context():
        assert db.session.get(Prediction, sample_prediction.id) is None
    assert not processed_file.exists()


def test_real_yolo_detect_image_smoke(tmp_path, sample_image_bytes):
    in_path = tmp_path / "synthetic.jpg"
    out_path = tmp_path / "synthetic_out.jpg"
    in_path.write_bytes(sample_image_bytes)

    result = detect_image(str(in_path), str(out_path), conf_threshold=0.25, iou_threshold=0.45)
    assert result["success"] is True
    assert result["media_type"] == "image"
    assert out_path.is_file()
