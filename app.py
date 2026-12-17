"""
app.py — Application factory.

Phase 2 version: minimal, just wires config + db + login_manager
so that scripts/initialize_db.py and scripts/create_admin.py can run.
Blueprints will be registered in Phase 4.
"""
import logging
import os
from logging.handlers import RotatingFileHandler

from flask import Flask, jsonify, render_template
from sqlalchemy import event

from config import get_config
from database_models import db, login_manager


def create_app(env: str | None = None) -> Flask:
    app = Flask(__name__, instance_relative_config=False)
    app.config.from_object(get_config(env))

    # ── Extensions ────────────────────────────────────────────────
    db.init_app(app)
    login_manager.init_app(app)

    if str(app.config.get("SQLALCHEMY_DATABASE_URI", "")).startswith("sqlite"):
        with app.app_context():
            @event.listens_for(db.engine, "connect")
            def _enable_sqlite_fks(dbapi_connection, _connection_record):
                cursor = dbapi_connection.cursor()
                cursor.execute("PRAGMA foreign_keys=ON")
                cursor.close()

    # ── Logging ───────────────────────────────────────────────────
    _configure_logging(app)

    # ── Directories ───────────────────────────────────────────────
    for key in ("UPLOAD_ORIGINALS", "UPLOAD_PROCESSED",
                "REPORT_PDF_DIR", "REPORT_EXCEL_DIR", "REPORT_CSV_DIR",
                "LOG_DIR"):
        os.makedirs(app.config[key], exist_ok=True)

    # ── Health check (useful for testing) ─────────────────────────
    @app.route("/_health")
    def _health():
        return jsonify({"status": "ok"})

    # ── Blueprints (Phase 4+) ─────────────────────────────────────
    from routes.admin_routes import admin_bp
    from routes.analytics_routes import analytics_bp
    from routes.auth_routes import auth_bp
    from routes.history_routes import history_bp
    from routes.live_routes import live_bp
    from routes.main_routes import main_bp
    from routes.prediction_routes import prediction_bp
    from routes.profile_routes import profile_bp
    from routes.report_routes import report_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(main_bp)
    app.register_blueprint(prediction_bp)
    app.register_blueprint(live_bp)
    app.register_blueprint(history_bp)
    app.register_blueprint(analytics_bp)
    app.register_blueprint(profile_bp)
    app.register_blueprint(report_bp)
    app.register_blueprint(admin_bp)

    @app.errorhandler(403)
    def forbidden(_error):
        return render_template("errors/403.html"), 403

    @app.errorhandler(404)
    def not_found(_error):
        return render_template("errors/404.html"), 404

    @app.errorhandler(413)
    def upload_too_large(_error):
        return render_template("errors/413.html"), 413

    return app


def _configure_logging(app: Flask) -> None:
    log_path = os.path.join(app.config["LOG_DIR"], "app.log")
    handler = RotatingFileHandler(log_path, maxBytes=1_000_000, backupCount=3)
    handler.setFormatter(logging.Formatter(
        "%(asctime)s %(levelname)s [%(name)s] %(message)s"))
    handler.setLevel(logging.INFO)
    app.logger.addHandler(handler)
    app.logger.setLevel(logging.INFO)


if __name__ == "__main__":
    create_app().run(debug=True)