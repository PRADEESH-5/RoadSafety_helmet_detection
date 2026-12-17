"""
services/model_service.py — Singleton YOLO loader + metadata reader.

Design:
    • get_model() returns the SAME YOLO instance on every call.
    • First call loads from disk (expensive — ~2-5s).
    • Subsequent calls return the cached instance (microseconds).
    • Metadata is loaded from models/model_metadata.json (produced by verify_model.py).
    • The .pkl is read via a restricted unpickler that only allows safe primitives.

Never call YOLO(...) anywhere else in the codebase.
"""
from __future__ import annotations

import json
import logging
import pickle
import threading

from pathlib import Path
from typing import Any

log = logging.getLogger(__name__)

# ── Safe unpickler ─────────────────────────────────────────────────
class _RestrictedUnpickler(pickle.Unpickler):
    """
    Refuses to import anything except a small allowlist of safe modules.
    This defeats arbitrary code execution if the .pkl is ever tampered with.
    """
    _ALLOWED_MODULES = {"numpy", "numpy.core", "numpy._core",
                        "builtins", "collections", "datetime"}
    _ALLOWED_BUILTINS = {
        "dict", "list", "tuple", "set", "frozenset",
        "int", "float", "str", "bytes", "bool", "NoneType",
    }

    def find_class(self, module, name):
        if module.split(".")[0] in self._ALLOWED_MODULES:
            if module == "builtins" and name not in self._ALLOWED_BUILTINS:
                raise pickle.UnpicklingError(
                    f"Blocked builtin during unpickle: {module}.{name}")
            return super().find_class(module, name)
        raise pickle.UnpicklingError(
            f"Blocked import during unpickle: {module}.{name}")


def _safe_load_pickle(path: Path) -> dict:
    """Load a .pkl file with the restricted unpickler. Returns {} on any failure."""
    if not path.exists():
        log.info("Pickle not found: %s", path)
        return {}
    try:
        with path.open("rb") as f:
            obj = _RestrictedUnpickler(f).load()
        if isinstance(obj, dict):
            return obj
        log.warning("Pickle top-level type is %s, not dict", type(obj).__name__)
        return {}
    except Exception as e:
        log.warning("Could not safely unpickle %s: %s", path, e)
        return {}


# ── Service singleton ──────────────────────────────────────────────
class ModelService:
    _instance: "ModelService | None" = None
    _lock = threading.Lock()

    def __init__(self, model_path: str, metadata_path: str, pickle_path: str):
        self.model_path = Path(model_path)
        self.metadata_path = Path(metadata_path)
        self.pickle_path = Path(pickle_path)

        self._model: Any = None            # ultralytics.YOLO instance
        self._load_lock = threading.Lock()  # guards lazy load
        self._metadata: dict = {}
        self._load_error: str | None = None

        self._load_metadata()

    # ── Singleton accessor ────────────────────────────────────────
    @classmethod
    def get_instance(cls) -> "ModelService":
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    # Import config lazily to avoid Flask app context need
                    from config import get_config
                    cfg = get_config()
                    cls._instance = cls(
                        model_path=cfg.MODEL_PATH,
                        metadata_path=cfg.MODEL_METADATA_PATH,
                        pickle_path=cfg.MODEL_PICKLE_PATH,
                    )
        return cls._instance

    # ── Lazy model load ───────────────────────────────────────────
    @property
    def model(self):
        """Return the cached YOLO model, loading on first access."""
        if self._model is not None:
            return self._model
        with self._load_lock:
            if self._model is not None:
                return self._model
            if not self.model_path.exists():
                self._load_error = f"Model file not found: {self.model_path}"
                raise FileNotFoundError(self._load_error)
            try:
                from ultralytics import YOLO
                log.info("Loading YOLO model from %s ...", self.model_path)
                self._model = YOLO(str(self.model_path))
                log.info(
                    "Model loaded. Task=%s Classes=%s",
                    getattr(self._model, "task", "?"),
                    getattr(self._model, "names", "?"),
                )
                return self._model
            except Exception as e:
                self._load_error = f"Failed to load YOLO model: {e}"
                log.exception("Model load failed")
                raise RuntimeError(self._load_error) from e

    # ── Metadata ──────────────────────────────────────────────────
    def _load_metadata(self) -> None:
        """Load model_metadata.json, fall back to .pkl, fall back to {}."""
        if self.metadata_path.exists():
            try:
                self._metadata = json.loads(
                    self.metadata_path.read_text(encoding="utf-8"))
                log.info("Loaded metadata from %s", self.metadata_path.name)
                return
            except json.JSONDecodeError as e:
                log.warning("Bad metadata JSON: %s", e)

        pkl = _safe_load_pickle(self.pickle_path)
        self._metadata = {
            "model_name": "YOLO Road Safety Model",
            "model_version": pkl.get("version", "unknown"),
            "training_epochs": pkl.get("epochs"),
            "image_size": pkl.get("imgsz", 640),
            "precision": pkl.get("precision"),
            "recall": pkl.get("recall"),
            "map50": pkl.get("mAP50") or pkl.get("map50"),
            "map50_95": pkl.get("mAP50-95") or pkl.get("map50_95"),
            "confusion_matrix": pkl.get("confusion_matrix"),
            "classes": pkl.get("classes"),
        }
        if not any(self._metadata.values()):
            log.warning("No metadata or pickle available — using defaults")

    @property
    def metadata(self) -> dict:
        return dict(self._metadata)

    @property
    def class_names(self) -> list[str]:
        """Prefer live model.names (truth), fall back to metadata."""
        try:
            m = self.model
            if hasattr(m, "names") and m.names:
                if isinstance(m.names, dict):
                    return [m.names[k] for k in sorted(m.names)]
                return list(m.names)
        except Exception:
            pass
        return self._metadata.get("classes") or [
            "With Helmet", "Without Helmet", "licence"]

    @property
    def load_error(self) -> str | None:
        return self._load_error

    def health(self) -> dict:
        """Status dict for admin panel + tests."""
        try:
            m = self.model
            return {
                "loaded": True,
                "path": str(self.model_path),
                "task": getattr(m, "task", None),
                "classes": self.class_names,
                "metadata": self.metadata,
            }
        except Exception as e:
            return {
                "loaded": False,
                "path": str(self.model_path),
                "error": str(e),
            }


# ── Module-level convenience ──────────────────────────────────────
def get_model_service() -> ModelService:
    return ModelService.get_instance()