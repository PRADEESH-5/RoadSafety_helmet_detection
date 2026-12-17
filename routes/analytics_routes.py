from flask import Blueprint, jsonify, render_template
from flask_login import current_user, login_required

from services.analytics_service import (
    get_analytics_summary,
    get_class_distribution,
    get_daily_activity,
)
from utils.decorators import active_user_required


analytics_bp = Blueprint("analytics", __name__, url_prefix="/analytics")


@analytics_bp.route("")
@login_required
@active_user_required
def dashboard():
    user_id = current_user.id
    return render_template(
        "analytics/dashboard.html",
        summary=get_analytics_summary(user_id),
        distribution=get_class_distribution(user_id),
        activity=get_daily_activity(user_id=user_id),
    )


@analytics_bp.route("/api")
@login_required
@active_user_required
def api():
    user_id = current_user.id
    return jsonify({
        "summary": get_analytics_summary(user_id),
        "distribution": get_class_distribution(user_id),
        "activity": get_daily_activity(user_id=user_id),
    })