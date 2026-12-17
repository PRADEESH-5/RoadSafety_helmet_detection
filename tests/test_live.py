import base64
from pathlib import Path

import numpy as np

from database_models import Detection, Prediction, db


class _FakeBoxes:
    def __init__(self, xyxy, conf, cls):
        self._xyxy = np.array(xyxy, dtype=float)
        self._conf = np.array(conf, dtype=float)
        self._cls = np.array(cls, dtype=float)

    def __len__(self):
        return len(self._cls)

    @property
    def xyxy(self):
        return _FakeTensor(self._xyxy)

    @property
    def conf(self):
        return _FakeTensor(self._conf)

    @property
    def cls(self):
        return _FakeTensor(self._cls)


class _FakeTensor:
    def __init__(self, arr):
        self._arr = arr

    def cpu(self):
        return self

    def numpy(self):
        return self._arr


class _FakeResult:
    def __init__(self):
        self.names = {0: "With Helmet", 1: "Without Helmet", 2: "licence"}
        self.boxes = _FakeBoxes(
            xyxy=[[10, 12, 55, 65], [70, 20, 110, 75]],
            conf=[0.92, 0.84],
            cls=[0, 2],
        )


class _FakeModel:
    def predict(self, **_kwargs):
        return [_FakeResult()]


class _FakeModelService:
    model = _FakeModel()


def _data_url(image_bytes: bytes) -> str:
    return "data:image/jpeg;base64," + base64.b64encode(image_bytes).decode("ascii")


def test_live_page_requires_login_and_renders(client, logged_in_client):
    anon = client.get("/prediction/live", follow_redirects=False)
    assert anon.status_code == 302
    assert "/auth/login" in anon.headers["Location"]

    page = logged_in_client.get("/prediction/live")
    assert page.status_code == 200
    assert b"Live webcam detection" in page.data
    assert b"/static/js/live.js" in page.data


def test_live_frame_rejects_invalid_payloads(logged_in_client):
    bad_json = logged_in_client.post("/prediction/live/frame", data="not-json")
    assert bad_json.status_code == 400
    assert bad_json.get_json()["success"] is False

    bad_img = logged_in_client.post(
        "/prediction/live/frame",
        json={"image": "data:image/jpeg;base64,not-valid-base64!!!", "save": False},
    )
    assert bad_img.status_code == 400
    assert bad_img.get_json()["success"] is False


def test_live_frame_inference_without_and_with_save(
    flask_app, logged_in_client, sample_image_bytes, monkeypatch
):
    monkeypatch.setattr("routes.live_routes.get_model_service", lambda: _FakeModelService())

    res = logged_in_client.post(
        "/prediction/live/frame",
        json={
            "image": _data_url(sample_image_bytes),
            "save": False,
            "include_annotated": False,
            "imgsz": 320,
        },
    )
    assert res.status_code == 200
    payload = res.get_json()
    assert payload["success"] is True
    assert payload["annotated"] is None
    assert len(payload["detections"]) == 2
    assert payload["frame_width"] == 160
    assert payload["frame_height"] == 120
    assert payload["counts"] == {
        "With Helmet": 1,
        "Without Helmet": 0,
        "licence": 1,
        "total": 2,
    }
    assert payload["prediction_id"] is None
    with flask_app.app_context():
        assert Prediction.query.count() == 0

    saved_res = logged_in_client.post(
        "/prediction/live/frame",
        json={
            "image": _data_url(sample_image_bytes),
            "save": True,
            "include_annotated": False,
            "imgsz": 416,
        },
    )
    assert saved_res.status_code == 200
    saved_payload = saved_res.get_json()
    assert saved_payload["annotated"].startswith("data:image/jpeg;base64,")
    pred_id = saved_payload["prediction_id"]
    assert isinstance(pred_id, int)

    with flask_app.app_context():
        pred = db.session.get(Prediction, pred_id)
        assert pred is not None
        assert pred.total_detections == 2
        assert pred.helmet_count == 1
        assert pred.licence_count == 1
        assert Detection.query.filter_by(prediction_id=pred_id).count() == 2
        assert (Path(flask_app.config["UPLOAD_PROCESSED"]) / pred.processed_filename).is_file()

    media_res = logged_in_client.get(f"/history/{pred_id}/media")
    assert media_res.status_code == 200


def test_live_frame_binary_jpeg_upload(flask_app, logged_in_client, sample_image_bytes, monkeypatch):
    monkeypatch.setattr("routes.live_routes.get_model_service", lambda: _FakeModelService())

    res = logged_in_client.post(
        "/prediction/live/frame?imgsz=256&confidence=0.25&iou=0.45&save=0&include_annotated=0",
        data=sample_image_bytes,
        content_type="image/jpeg",
    )
    assert res.status_code == 200
    payload = res.get_json()
    assert payload["success"] is True
    assert payload["annotated"] is None
    assert len(payload["detections"]) == 2
    assert payload["frame_width"] == 160
    assert payload["frame_height"] == 120


def test_live_frame_real_yolo_smoke(logged_in_client, sample_image_bytes):
    res = logged_in_client.post(
        "/prediction/live/frame",
        json={"image": _data_url(sample_image_bytes), "save": False},
    )
    assert res.status_code == 200
    payload = res.get_json()
    assert payload["success"] is True
    assert payload["annotated"].startswith("data:image/jpeg;base64,")
    assert isinstance(payload["processing_time"], float)
