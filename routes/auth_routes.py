from urllib.parse import urlparse

from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required, login_user, logout_user

from database_models import User, db
from utils.constants import ROLE_USER
from utils.validators import password_strength


auth_bp = Blueprint("auth", __name__, url_prefix="/auth")


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return redirect(url_for("admin.dashboard" if current_user.is_admin else "main.dashboard"))

    if request.method == "POST":
        full_name = request.form.get("full_name", "").strip()
        email = request.form.get("email", "").strip().lower()
        phone = request.form.get("phone", "").strip()
        password = request.form.get("password", "")
        confirm = request.form.get("confirm_password", "")

        valid_password, password_error = password_strength(password)
        if len(full_name) < 2:
            flash("Please enter your full name.", "danger")
        elif "@" not in email or "." not in email:
            flash("Please enter a valid email address.", "danger")
        elif len(phone) < 7:
            flash("Please enter a valid phone number.", "danger")
        elif password != confirm:
            flash("Passwords do not match.", "danger")
        elif not valid_password:
            flash(password_error, "danger")
        elif User.query.filter_by(email=email).first():
            flash("An account with that email already exists.", "danger")
        else:
            user = User(
                full_name=full_name,
                email=email,
                phone=phone,
                role=ROLE_USER,
                is_active=True,
            )
            user.set_password(password)
            db.session.add(user)
            db.session.commit()
            login_user(user)
            return redirect(url_for("main.dashboard"))

    return render_template("auth/register.html")


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("admin.dashboard" if current_user.is_admin else "main.dashboard"))

    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        remember = request.form.get("remember") == "on"
        user = User.query.filter_by(email=email).first()
        if user is None or not user.check_password(password):
            flash("Invalid email or password.", "danger")
        elif not user.is_active:
            flash("This account has been deactivated.", "danger")
        else:
            login_user(user, remember=remember)
            next_page = request.args.get("next", "")
            parsed = urlparse(next_page)
            safe_next = (
                next_page
                if next_page.startswith("/") and not next_page.startswith("//") and not parsed.netloc
                else None
            )
            default_dest = url_for("admin.dashboard" if user.is_admin else "main.dashboard")
            return redirect(safe_next or default_dest)

    return render_template("auth/login.html")


@auth_bp.route("/logout")
@login_required
def logout():
    logout_user()
    return redirect(url_for("main.index"))