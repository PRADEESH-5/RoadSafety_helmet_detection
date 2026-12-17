from database_models import User, db
from utils.constants import ROLE_ADMIN, ROLE_USER


def test_health_and_home_pages(client):
    res = client.get("/_health")
    assert res.status_code == 200
    assert res.get_json() == {"status": "ok"}

    home = client.get("/")
    assert home.status_code == 200
    assert b"RoadSafety" in home.data


def test_register_success_and_duplicate_rejected(flask_app, client):
    res = client.post(
        "/auth/register",
        data={
            "full_name": "New Rider",
            "email": "newrider@example.com",
            "phone": "1234567890",
            "password": "ValidPass!123",
            "confirm_password": "ValidPass!123",
        },
        follow_redirects=True,
    )
    assert res.status_code == 200
    assert b"Your account has been created." not in res.data
    assert b"Welcome, New Rider" in res.data
    with flask_app.app_context():
        user = User.query.filter_by(email="newrider@example.com").first()
        assert user is not None
        assert user.role == ROLE_USER

    client.get("/auth/logout")
    dup = client.post(
        "/auth/register",
        data={
            "full_name": "New Rider",
            "email": "newrider@example.com",
            "phone": "1234567890",
            "password": "ValidPass!123",
            "confirm_password": "ValidPass!123",
        },
        follow_redirects=True,
    )
    assert b"already exists" in dup.data


def test_login_logout_and_open_redirect_protection(client, regular_user):
    bad = client.post(
        "/auth/login",
        data={"email": regular_user.email, "password": "WrongPassword!1"},
        follow_redirects=True,
    )
    assert b"Invalid email or password." in bad.data

    res = client.post(
        "/auth/login?next=https://evil.example.com/phish",
        data={"email": regular_user.email, "password": "StrongPass!1"},
        follow_redirects=False,
    )
    assert res.status_code == 302
    assert res.headers["Location"].endswith("/dashboard")

    dash = client.get("/dashboard")
    assert dash.status_code == 200
    assert b"Welcome back." not in dash.data

    out = client.get("/auth/logout", follow_redirects=True)
    assert out.status_code == 200
    assert b"You have been logged out." not in out.data
    assert client.get("/dashboard", follow_redirects=False).status_code == 302


def test_inactive_user_cannot_login(flask_app, client, regular_user):
    with flask_app.app_context():
        user = db.session.get(User, regular_user.id)
        user.is_active = False
        db.session.commit()

    res = client.post(
        "/auth/login",
        data={"email": regular_user.email, "password": "StrongPass!1"},
        follow_redirects=True,
    )
    assert b"deactivated" in res.data


def test_protected_route_redirects_anonymous_user(client):
    res = client.get("/dashboard", follow_redirects=False)
    assert res.status_code == 302
    assert "/auth/login" in res.headers["Location"]


def test_profile_update_and_password_change(flask_app, logged_in_client, regular_user):
    res = logged_in_client.post(
        "/profile",
        data={
            "action": "details",
            "full_name": "Alice Updated",
            "phone": "9998887776",
        },
        follow_redirects=True,
    )
    assert res.status_code == 200
    assert b"Profile updated." not in res.data
    with flask_app.app_context():
        updated = db.session.get(User, regular_user.id)
        assert updated.full_name == "Alice Updated"
        assert updated.phone == "9998887776"

    pw_res = logged_in_client.post(
        "/profile",
        data={
            "action": "password",
            "current_password": "StrongPass!1",
            "new_password": "NewStrong!234",
            "confirm_password": "NewStrong!234",
        },
        follow_redirects=True,
    )
    assert pw_res.status_code == 200
    assert b"Password changed." not in pw_res.data
    with flask_app.app_context():
        assert db.session.get(User, regular_user.id).check_password("NewStrong!234")


def test_admin_rbac_and_user_management(flask_app, logged_in_client, admin_client, regular_user, admin_user, monkeypatch):
    class _DummyModelService:
        def health(self):
            return {"loaded": True, "classes": ["With Helmet", "Without Helmet", "licence"]}

    monkeypatch.setattr("routes.admin_routes.get_model_service", lambda: _DummyModelService())

    assert logged_in_client.get("/admin").status_code == 403
    assert logged_in_client.get("/admin/users").status_code == 403

    dash = admin_client.get("/admin")
    assert dash.status_code == 200
    assert b"Administration" in dash.data

    toggle = admin_client.post(f"/admin/users/{regular_user.id}/toggle", follow_redirects=True)
    assert toggle.status_code == 200
    with flask_app.app_context():
        assert db.session.get(User, regular_user.id).is_active is False

    # Admin accounts cannot be deactivated
    admin_toggle = admin_client.post(f"/admin/users/{admin_user.id}/toggle", follow_redirects=True)
    assert b"cannot be deactivated" in admin_toggle.data
    with flask_app.app_context():
        assert db.session.get(User, admin_user.id).is_active is True

    role_change = admin_client.post(
        f"/admin/users/{regular_user.id}/role",
        data={"role": ROLE_ADMIN},
        follow_redirects=True,
    )
    assert role_change.status_code == 200
    with flask_app.app_context():
        assert db.session.get(User, regular_user.id).role == ROLE_ADMIN
