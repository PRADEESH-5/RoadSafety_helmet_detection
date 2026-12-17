from flask import Blueprint, flash, render_template, request
from flask_login import current_user, login_required

from database_models import db
from utils.decorators import active_user_required
from utils.validators import password_strength


profile_bp = Blueprint("profile", __name__, url_prefix="/profile")


@profile_bp.route("", methods=["GET", "POST"])
@login_required
@active_user_required
def view():
    if request.method == "POST":
        action = request.form.get("action")
        if action == "details":
            full_name = request.form.get("full_name", "").strip()
            phone = request.form.get("phone", "").strip()
            if len(full_name) < 2 or len(phone) < 7:
                flash("Please provide a valid name and phone number.", "danger")
            else:
                current_user.full_name = full_name
                current_user.phone = phone
                db.session.commit()
        elif action == "password":
            current_password = request.form.get("current_password", "")
            new_password = request.form.get("new_password", "")
            confirm = request.form.get("confirm_password", "")
            valid, error = password_strength(new_password)
            if not current_user.check_password(current_password):
                flash("Current password is incorrect.", "danger")
            elif new_password != confirm:
                flash("New passwords do not match.", "danger")
            elif not valid:
                flash(error, "danger")
            else:
                current_user.set_password(new_password)
                db.session.commit()
    return render_template("profile/view.html")