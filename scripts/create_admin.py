"""
scripts/create_admin.py — Create the first admin account.

Usage:
    python -m scripts.create_admin
    # or with .env values:
    ADMIN_EMAIL=admin@x.com ADMIN_PASSWORD=Strong!Pass123 python -m scripts.create_admin

Behavior:
    • If ADMIN_EMAIL / ADMIN_PASSWORD are set in .env, uses them
    • Otherwise prompts interactively (password hidden via getpass)
    • Refuses to create if email already exists
    • Refuses passwords < 12 chars for admin accounts (stronger than users)
"""
import os
import sys
import getpass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import create_app
from database_models import db, User
from utils.constants import ROLE_ADMIN


def _fail(msg: str, code: int = 1):
    print(f"[ERROR] {msg}", file=sys.stderr)
    sys.exit(code)


def main():
    app = create_app("development")
    with app.app_context():
        email = (os.getenv("ADMIN_EMAIL") or "").strip().lower()
        password = os.getenv("ADMIN_PASSWORD") or ""
        full_name = os.getenv("ADMIN_FULL_NAME") or ""
        phone = os.getenv("ADMIN_PHONE") or ""

        if not email:
            email = input("Admin email: ").strip().lower()
        if not full_name:
            full_name = input("Admin full name: ").strip()
        if not phone:
            phone = input("Admin phone: ").strip()
        if not password:
            password = getpass.getpass("Admin password (min 12 chars): ")
            confirm = getpass.getpass("Confirm password: ")
            if password != confirm:
                _fail("Passwords do not match.")

        # ── Validation ────────────────────────────────────────────
        if "@" not in email:
            _fail("Invalid email address.")
        if len(password) < 12:
            _fail("Admin password must be at least 12 characters.")
        if User.query.filter_by(email=email).first():
            _fail(f"A user with email '{email}' already exists.")

        # ── Create ────────────────────────────────────────────────
        admin = User(
            full_name=full_name or "Administrator",
            email=email,
            phone=phone or "N/A",
            role=ROLE_ADMIN,
        )
        admin.set_password(password)
        admin.is_active = True
        db.session.add(admin)
        db.session.commit()

        print("\n[OK] Admin account created.")
        print(f"     Email: {admin.email}")
        print(f"     Role : {admin.role}")
        print(f"     ID   : {admin.id}")


if __name__ == "__main__":
    main()