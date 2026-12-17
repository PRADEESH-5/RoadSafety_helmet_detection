from flask import Blueprint, render_template
from flask_login import current_user, login_required

from database_models import Prediction
from services.analytics_service import get_analytics_summary
from utils.decorators import active_user_required


main_bp = Blueprint("main", __name__)


@main_bp.route("/")
def index():
    if current_user.is_authenticated:
        return render_template("main/index.html", authenticated=True)
    return render_template("main/index.html", authenticated=False)


@main_bp.route("/dashboard")
@login_required
@active_user_required
def dashboard():
    summary = get_analytics_summary(current_user.id)
    recent = Prediction.query.filter_by(user_id=current_user.id).order_by(
        Prediction.created_at.desc()).limit(5).all()
    return render_template(
        "main/dashboard.html",
        summary=summary,
        recent_predictions=recent,
    )