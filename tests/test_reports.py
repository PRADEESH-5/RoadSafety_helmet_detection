import csv

from openpyxl import load_workbook

from services.analytics_service import (
    get_analytics_summary,
    get_class_distribution,
    get_daily_activity,
)
from services.report_service import (
    generate_csv_report,
    generate_excel_report,
    generate_pdf_report,
)


def test_analytics_services_and_routes(flask_app, logged_in_client, admin_client, regular_user, other_user, sample_prediction):
    with flask_app.app_context():
        summary = get_analytics_summary(regular_user.id)
        assert summary["total_predictions"] == 1
        assert summary["total_detections"] == 4
        assert summary["helmet_count"] == 2
        assert summary["no_helmet_count"] == 1
        assert summary["licence_count"] == 1

        other_summary = get_analytics_summary(other_user.id)
        assert other_summary["total_predictions"] == 0

        dist = get_class_distribution(regular_user.id)
        assert dist == {"With Helmet": 2, "Without Helmet": 1, "licence": 1}

        activity = get_daily_activity(days=30, user_id=regular_user.id)
        assert len(activity) == 1
        assert activity[0]["predictions"] == 1

    page = logged_in_client.get("/analytics")
    assert page.status_code == 200
    assert b"Analytics" in page.data

    api = logged_in_client.get("/analytics/api")
    assert api.status_code == 200
    payload = api.get_json()
    assert payload["summary"]["total_predictions"] == 1

    admin_api = admin_client.get("/analytics/api")
    assert admin_api.status_code == 200
    assert admin_api.get_json()["summary"]["total_predictions"] == 0

    with flask_app.app_context():
        assert get_analytics_summary(user_id=None)["total_predictions"] == 1


def test_report_generators_create_valid_files(flask_app, tmp_path, regular_user, sample_prediction):
    csv_path = tmp_path / "report.csv"
    xlsx_path = tmp_path / "report.xlsx"
    pdf_path = tmp_path / "report.pdf"

    with flask_app.app_context():
        generate_csv_report(str(csv_path), user_id=regular_user.id)
        generate_excel_report(str(xlsx_path), user_id=regular_user.id)
        generate_pdf_report(str(pdf_path), user_id=regular_user.id)

    with csv_path.open("r", encoding="utf-8") as fh:
        rows = list(csv.reader(fh))
    assert len(rows) == 2
    assert rows[1][2] == "rider.jpg"

    wb = load_workbook(xlsx_path)
    sheet = wb.active
    assert sheet.max_row == 2
    assert sheet["C2"].value == "rider.jpg"

    pdf_bytes = pdf_path.read_bytes()
    assert pdf_bytes.startswith(b"%PDF-")


def test_report_routes_and_permissions(client, logged_in_client, other_user, sample_prediction):
    assert logged_in_client.get("/reports").status_code == 200

    for fmt, ctype in (
        ("csv", "text/csv"),
        ("xlsx", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"),
        ("pdf", "application/pdf"),
    ):
        res = logged_in_client.post(
            "/reports/generate",
            data={"format": fmt, "prediction_id": sample_prediction.id},
        )
        assert res.status_code == 200
        assert ctype in res.content_type

    bad = logged_in_client.post(
        "/reports/generate",
        data={"format": "docx"},
        follow_redirects=True,
    )
    assert bad.status_code == 200
    assert b"Unsupported report format." in bad.data

    missing = logged_in_client.post(
        "/reports/generate",
        data={"format": "pdf", "prediction_id": 99999},
    )
    assert missing.status_code == 404

    client.post("/auth/login", data={"email": other_user.email, "password": "StrongPass!2"})
    forbidden = client.post(
        "/reports/generate",
        data={"format": "pdf", "prediction_id": sample_prediction.id},
    )
    assert forbidden.status_code == 403
