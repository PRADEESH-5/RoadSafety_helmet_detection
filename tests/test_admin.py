from pathlib import Path

from database_models import ModelInformation, Prediction, User, db
from utils.constants import ROLE_ADMIN, ROLE_USER


class _DummyModelService:
    def health(self):
        return {
            "loaded": True,
            "path": "models/best.pt",
            "task": "detect",
            "classes": ["With Helmet", "Without Helmet", "licence"],
        }


def test_admin_tabs_require_admin_role(logged_in_client, regular_user, sample_prediction):
    assert logged_in_client.get("/admin/predictions").status_code == 403
    assert logged_in_client.get("/admin/reports").status_code == 403
    assert logged_in_client.get("/admin/model").status_code == 403
    assert logged_in_client.post("/admin/model/sync").status_code == 403
    assert logged_in_client.post("/admin/reports/generate").status_code == 403
    assert logged_in_client.post("/admin/users/create").status_code == 403
    assert logged_in_client.post(f"/admin/users/{regular_user.id}/delete").status_code == 403
    assert logged_in_client.post(f"/admin/predictions/{sample_prediction.id}/delete").status_code == 403

    # User panel does not expose admin links
    dash = logged_in_client.get("/dashboard")
    assert dash.status_code == 200
    assert b'href="/admin"' not in dash.data


def test_admin_users_filter_create_and_delete(
    flask_app, admin_client, regular_user, admin_user
):
    filtered = admin_client.get("/admin/users?q=alice&role=USER&status=active")
    assert filtered.status_code == 200
    assert b"alice@example.com" in filtered.data
    assert b"admin@example.com" not in filtered.data

    created = admin_client.post(
        "/admin/users/create",
        data={
            "full_name": "Created Operator",
            "email": "operator@example.com",
            "phone": "5550001111",
            "role": ROLE_USER,
            "password": "Operator!123",
        },
        follow_redirects=True,
    )
    assert created.status_code == 200
    assert b"Created user account for operator@example.com." not in created.data

    with flask_app.app_context():
        op_user = User.query.filter_by(email="operator@example.com").first()
        assert op_user is not None
        op_id = op_user.id

    # Admin cannot demote self
    self_demote = admin_client.post(
        f"/admin/users/{admin_user.id}/role",
        data={"role": ROLE_USER},
        follow_redirects=True,
    )
    assert b"cannot demote your own" in self_demote.data

    # Delete created user
    deleted = admin_client.post(f"/admin/users/{op_id}/delete", follow_redirects=True)
    assert deleted.status_code == 200
    assert b"Deleted user operator@example.com" not in deleted.data
    with flask_app.app_context():
        assert db.session.get(User, op_id) is None


def test_admin_predictions_audit_and_delete(
    flask_app, admin_client, sample_prediction
):
    page = admin_client.get("/admin/predictions?violations=1&q=rider")
    assert page.status_code == 200
    assert b"rider.jpg" in page.data

    processed_file = (
        Path(flask_app.config["UPLOAD_PROCESSED"]) / sample_prediction.processed_filename
    )
    assert processed_file.is_file()

    res = admin_client.post(
        f"/admin/predictions/{sample_prediction.id}/delete",
        follow_redirects=True,
    )
    assert res.status_code == 200
    assert b"Prediction deleted." not in res.data
    assert not processed_file.exists()
    with flask_app.app_context():
        assert db.session.get(Prediction, sample_prediction.id) is None


def test_admin_model_tab_and_sync_metrics(flask_app, admin_client, monkeypatch):
    monkeypatch.setattr(
        "routes.admin_routes.get_model_service", lambda: _DummyModelService()
    )

    page = admin_client.get("/admin/model")
    assert page.status_code == 200
    assert b"Model &amp; diagnostics" in page.data or b"Model & diagnostics" in page.data

    sync = admin_client.post("/admin/model/sync", follow_redirects=True)
    assert sync.status_code == 200
    assert b"Model evaluation metrics synced" not in sync.data

    with flask_app.app_context():
        info = ModelInformation.query.first()
        assert info is not None
        assert info.classes == ["With Helmet", "Without Helmet"]
        assert info.recall is not None and info.recall > 0.9
        assert info.map50 is not None and info.map50 > 0.5


def test_admin_login_redirects_to_admin_and_manages_user_reports(
    flask_app, client, admin_user, regular_user, sample_prediction
):
    login_res = client.post(
        "/auth/login",
        data={"email": admin_user.email, "password": "AdminStrong!123"},
        follow_redirects=False,
    )
    assert login_res.status_code == 302
    assert login_res.headers["Location"].endswith("/admin")

    gen = client.post(
        "/admin/reports/generate",
        data={"user_id": regular_user.id, "format": "csv"},
        follow_redirects=True,
    )
    assert gen.status_code == 200
    assert b"Generated CSV report:" not in gen.data

    csv_files = list(Path(flask_app.config["REPORT_CSV_DIR"]).glob("*.csv"))
    assert len(csv_files) == 1
    filename = csv_files[0].name

    with client.get(f"/admin/reports/download/csv/{filename}") as dl:
        assert dl.status_code == 200
        assert b"rider.jpg" in dl.data

    delete_res = client.post(
        f"/admin/reports/delete/csv/{filename}",
        follow_redirects=True,
    )
    assert delete_res.status_code == 200
    assert f"Deleted report {filename}.".encode() not in delete_res.data
    assert not csv_files[0].exists()
