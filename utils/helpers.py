"""Shared filename, pagination, and directory helpers."""
from __future__ import annotations

import math
import os
import re
import uuid

from werkzeug.utils import secure_filename


def safe_filename(original_name: str) -> str:
    base = secure_filename(original_name or "upload")
    stem, separator, extension = base.rpartition(".")
    extension = re.sub(r"[^a-z0-9]", "", extension.lower())
    if not separator or not extension:
        stem = base
        extension = ""
    return f"{uuid.uuid4().hex}_{stem[:80]}{'.' + extension if extension else ''}"


def get_extension(filename: str) -> str:
    return filename.rsplit(".", 1)[1].lower() if "." in filename else ""


def humanize_duration(seconds: float) -> str:
    seconds = max(0.0, float(seconds))
    if seconds < 1:
        return f"{seconds * 1000:.0f} ms"
    if seconds < 60:
        return f"{seconds:.1f} s"
    minutes, remainder = divmod(seconds, 60)
    return f"{int(minutes)}m {remainder:.0f}s"


def paginate(query, page: int, per_page: int) -> dict:
    page = max(1, int(page or 1))
    per_page = max(1, int(per_page or 1))
    total = query.count()
    pages = max(1, math.ceil(total / per_page))
    page = min(page, pages)
    items = query.offset((page - 1) * per_page).limit(per_page).all()
    return {
        "items": items,
        "page": page,
        "per_page": per_page,
        "total": total,
        "pages": pages,
        "has_prev": page > 1,
        "has_next": page < pages,
    }


def ensure_directories(*paths: str) -> None:
    for path in paths:
        os.makedirs(path, exist_ok=True)
