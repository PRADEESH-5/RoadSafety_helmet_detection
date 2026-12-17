"""
services/__init__.py — Public service API.

Import as:
    from services import get_model_service, detect_image, detect_video
"""
from services.model_service import get_model_service, ModelService
from services.detection_service import detect_image
from services.video_service import detect_video

__all__ = [
    "get_model_service", "ModelService",
    "detect_image", "detect_video",
]