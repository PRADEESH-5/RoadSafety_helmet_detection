"""
utils/decorators.py — Role-based access control decorators.

NEVER enforce admin access by hiding buttons. Always enforce on the backend:
    @admin_required
    def my_view(): ...
"""
from functools import wraps
from flask import abort, flash, redirect, url_for
from flask_login import current_user

from utils.constants import ROLE_ADMIN


def admin_required(view):
    """
    Allow only logged-in users with role == 'ADMIN'.
    Guests → redirect to login.
    Logged-in non-admins → 403.
    """
    @wraps(view)
    def wrapper(*args, **kwargs):
        if not current_user.is_authenticated:
            flash("Please log in first.", "warning")
            return redirect(url_for("auth.login"))
        if current_user.role != ROLE_ADMIN:
            abort(403)
        return view(*args, **kwargs)
    return wrapper


def active_user_required(view):
    """
    Block deactivated accounts even if they have a valid session.
    Apply to all sensitive routes alongside @login_required.
    """
    @wraps(view)
    def wrapper(*args, **kwargs):
        if not current_user.is_authenticated:
            return redirect(url_for("auth.login"))
        if not current_user.is_active:
            flash("Your account has been deactivated.", "danger")
            return redirect(url_for("auth.logout"))
        return view(*args, **kwargs)
    return wrapper


def ownership_required(model, id_kwarg="prediction_id"):
    """
    Ensure the current user owns the record referenced by the route kwarg.
    Admins bypass (they may audit any record).

    Usage:
        @login_required
        @ownership_required(Prediction)
        def view_prediction(prediction_id): ...
    """
    def decorator(view):
        @wraps(view)
        def wrapper(*args, **kwargs):
            record_id = kwargs.get(id_kwarg)
            record = model.query.get(record_id) if record_id else None
            if record is None:
                abort(404)
            if (not current_user.is_admin
                    and getattr(record, "user_id", None) != current_user.id):
                abort(403)
            return view(*args, **kwargs)
        return wrapper
    return decorator