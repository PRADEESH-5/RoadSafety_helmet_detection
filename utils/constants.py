"""
utils/constants.py — Application-wide constants.
Edit CLASS_NAME_* if your model outputs different strings.
"""

# ⚠️ EDIT IF NEEDED: must match your model.names values exactly.
CLASS_WITH_HELMET    = "With Helmet"
CLASS_WITHOUT_HELMET = "Without Helmet"
CLASS_LICENCE        = "licence"

# Ordered list — used to render consistent class ordering in UI
CLASS_NAMES = [CLASS_WITH_HELMET, CLASS_WITHOUT_HELMET, CLASS_LICENCE]

# Map class → color used in bounding boxes and charts
CLASS_COLORS = {
    CLASS_WITH_HELMET:    "#22c55e",   # green
    CLASS_WITHOUT_HELMET: "#ef4444",   # red
    CLASS_LICENCE:        "#3b82f6",   # blue
}

# ── File validation ───────────────────────────────────────────────
ALLOWED_IMAGE_EXTS = {"jpg", "jpeg", "png", "bmp", "webp"}
ALLOWED_VIDEO_EXTS = {"mp4", "avi", "mov", "mkv", "webm"}
ALLOWED_IMAGE_MIMES = {
    "image/jpeg", "image/png", "image/bmp", "image/webp",
}
ALLOWED_VIDEO_MIMES = {
    "video/mp4", "video/x-msvideo", "video/quicktime",
    "video/x-matroska", "video/webm",
}

# ── Roles ─────────────────────────────────────────────────────────
ROLE_USER  = "USER"
ROLE_ADMIN = "ADMIN"

# ── Pagination ────────────────────────────────────────────────────
HISTORY_PAGE_SIZE = 15
ADMIN_USERS_PAGE_SIZE = 20

# ── Roles for Jinja checks ────────────────────────────────────────
ROLE_CHOICES = (ROLE_USER, ROLE_ADMIN)