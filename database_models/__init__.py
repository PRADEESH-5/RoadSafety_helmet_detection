"""
database_models/__init__.py — Single source of the db and login_manager.

Importing rule across the app:
    from database_models import db, User, Prediction, Detection, ModelInformation
Never import directly from user.py etc. — always go through this package.
"""
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager

db = SQLAlchemy()
login_manager = LoginManager()

# login_manager configuration lives here so blueprints don't duplicate it
login_manager.login_view = "auth.login"
login_manager.login_message = "Please log in to access this page."
login_manager.login_message_category = "warning"
login_manager.session_protection = "strong"

# Imported LAST to avoid circular imports (models import `db` from this file)
from database_models.user import User                    # noqa: E402,F401
from database_models.prediction import Prediction        # noqa: E402,F401
from database_models.detection import Detection          # noqa: E402,F401
from database_models.model_information import ModelInformation  # noqa: E402,F401

__all__ = [
    "db", "login_manager",
    "User", "Prediction", "Detection", "ModelInformation",
]