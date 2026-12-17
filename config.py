"""
config.py — Application configuration.

Three profiles:
    DevelopmentConfig — local dev, debug on, SQLite
    TestingConfig     — in-memory SQLite, CSRF off (for pytest)
    ProductionConfig  — strict, requires env vars

Load via:
    from config import get_config
    app.config.from_object(get_config())
"""
import os
from pathlib import Path
from datetime import timedelta
from dotenv import load_dotenv

# Load .env from project root regardless of CWD
BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")


class BaseConfig:
    """Shared settings for all environments."""

    # ── Paths ─────────────────────────────────────────────────────
    BASE_DIR = BASE_DIR
    MODEL_PATH = str(BASE_DIR / os.getenv("MODEL_PATH", "models/best.pt"))
    MODEL_PICKLE_PATH = str(BASE_DIR / os.getenv(
        "MODEL_PICKLE_PATH", "models/RoadSafety_Model.pkl"))
    MODEL_METADATA_PATH = str(BASE_DIR / os.getenv(
        "MODEL_METADATA_PATH", "models/model_metadata.json"))

    UPLOAD_ORIGINALS = str(BASE_DIR / os.getenv(
        "UPLOAD_ORIGINALS", "uploads/originals"))
    UPLOAD_PROCESSED = str(BASE_DIR / os.getenv(
        "UPLOAD_PROCESSED", "uploads/processed"))

    REPORT_PDF_DIR = str(BASE_DIR / os.getenv(
        "REPORT_PDF_DIR", "reports/pdf"))
    REPORT_EXCEL_DIR = str(BASE_DIR / os.getenv(
        "REPORT_EXCEL_DIR", "reports/excel"))
    REPORT_CSV_DIR = str(BASE_DIR / os.getenv(
        "REPORT_CSV_DIR", "reports/csv"))

    LOG_DIR = str(BASE_DIR / "logs")

    # ── Flask ─────────────────────────────────────────────────────
    SECRET_KEY = os.getenv("SECRET_KEY", "dev-only-insecure-key-change-me")
    WTF_CSRF_SECRET_KEY = os.getenv("WTF_CSRF_SECRET_KEY", SECRET_KEY)

    # ── Database ──────────────────────────────────────────────────
    _db_url = os.getenv("DATABASE_URL", "sqlite:///database/roadsafety.db")
    # If SQLite path is relative, anchor it to BASE_DIR
    if _db_url.startswith("sqlite:///") and not os.path.isabs(_db_url[10:]):
        _db_url = "sqlite:///" + str(BASE_DIR / _db_url[10:])
    SQLALCHEMY_DATABASE_URI = _db_url
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {
        "pool_pre_ping": True,
        "pool_recycle": 300,
    }

    # ── Session / security ────────────────────────────────────────
    PERMANENT_SESSION_LIFETIME = timedelta(hours=12)
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    REMEMBER_COOKIE_HTTPONLY = True
    REMEMBER_COOKIE_DURATION = timedelta(days=14)

    # ── Uploads ───────────────────────────────────────────────────
    MAX_CONTENT_LENGTH = int(os.getenv("MAX_VIDEO_SIZE_MB", "200")) * 1024 * 1024
    MAX_IMAGE_SIZE_MB = int(os.getenv("MAX_IMAGE_SIZE_MB", "10"))

    # ── Detection ─────────────────────────────────────────────────
    CONFIDENCE_THRESHOLD = float(os.getenv("CONFIDENCE_THRESHOLD", "0.25"))
    IOU_THRESHOLD = float(os.getenv("IOU_THRESHOLD", "0.45"))

    # ── WTForms ───────────────────────────────────────────────────
    WTF_CSRF_ENABLED = True
    WTF_CSRF_TIME_LIMIT = None  # token valid for session lifetime


class DevelopmentConfig(BaseConfig):
    DEBUG = True
    TESTING = False
    SQLALCHEMY_ECHO = False


class TestingConfig(BaseConfig):
    """In-memory DB, CSRF off — used only by pytest."""
    DEBUG = False
    TESTING = True
    WTF_CSRF_ENABLED = False
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    SECRET_KEY = "test-secret"
    WTF_CSRF_SECRET_KEY = "test-csrf"


class ProductionConfig(BaseConfig):
    DEBUG = False
    TESTING = False
    SESSION_COOKIE_SECURE = True   # HTTPS only
    REMEMBER_COOKIE_SECURE = True

    def __init__(self):
        if self.SECRET_KEY == "dev-only-insecure-key-change-me":
            raise RuntimeError(
                "SECRET_KEY is insecure in production. Set SECRET_KEY in .env.")


_CONFIGS = {
    "development": DevelopmentConfig,
    "testing": TestingConfig,
    "production": ProductionConfig,
}


def get_config(name: str | None = None):
    """Return the config class for the current FLASK_ENV."""
    name = name or os.getenv("FLASK_ENV", "development")
    return _CONFIGS.get(name, DevelopmentConfig)