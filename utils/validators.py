"""Upload and password validation helpers."""
from __future__ import annotations

import re
from typing import Any

from utils.constants import (
    ALLOWED_IMAGE_EXTS,
    ALLOWED_IMAGE_MIMES,
    ALLOWED_VIDEO_EXTS,
    ALLOWED_VIDEO_MIMES,
)
from utils.helpers import get_extension


def _validate_upload(
    upload: Any,
    allowed_extensions: set[str],
    allowed_mimes: set[str],
    max_bytes: int,
) -> tuple[bool, str | None]:
    if upload is None or not upload.filename:
        return False, "Please select a file."
    extension = get_extension(upload.filename)
    if extension not in allowed_extensions:
        return False, "Unsupported file type."
    if upload.mimetype not in allowed_mimes:
        return False, "The uploaded file has an unsupported media type."
    upload.stream.seek(0, 2)
    size = upload.stream.tell()
    upload.stream.seek(0)
    if size <= 0:
        return False, "The uploaded file is empty."
    if size > max_bytes:
        return False, "The uploaded file exceeds the size limit."
    return True, None


def validate_image_upload(upload: Any, max_mb: int = 10) -> tuple[bool, str | None]:
    return _validate_upload(
        upload, ALLOWED_IMAGE_EXTS, ALLOWED_IMAGE_MIMES, max_mb * 1024 * 1024)


def validate_video_upload(upload: Any, max_mb: int = 200) -> tuple[bool, str | None]:
    return _validate_upload(
        upload, ALLOWED_VIDEO_EXTS, ALLOWED_VIDEO_MIMES, max_mb * 1024 * 1024)


def password_strength(password: str) -> tuple[bool, str | None]:
    if len(password) < 8:
        return False, "Password must be at least 8 characters."
    if not re.search(r"[A-Z]", password):
        return False, "Password must contain an uppercase letter."
    if not re.search(r"[a-z]", password):
        return False, "Password must contain a lowercase letter."
    if not re.search(r"\d", password):
        return False, "Password must contain a number."
    if not re.search(r"[^A-Za-z0-9]", password):
        return False, "Password must contain a special character."
    return True, None