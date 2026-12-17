"""
scripts/verify_model.py — Model sanity checker.

Usage:
    python -m scripts.verify_model

Outputs:
    • best.pt loads ✔
    • Class names (must match utils/constants.py)
    • Task type (detect)
    • .pkl structure keys (values are summarised, not printed raw)
    • Writes models/model_metadata.json (human-readable) for app consumption
"""
import json
import pickle
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

MODEL_PATH = ROOT / "models" / "best.pt"
PICKLE_PATH = ROOT / "models" / "RoadSafety_Model.pkl"
METADATA_OUT = ROOT / "models" / "model_metadata.json"


def check_model():
    if not MODEL_PATH.exists():
        print(f"[FAIL] {MODEL_PATH} not found.")
        return None
    try:
        from ultralytics import YOLO
        model = YOLO(str(MODEL_PATH))
        print(f"[OK] best.pt loaded.")
        print(f"     Task  : {model.task}")
        print(f"     Names : {model.names}")
        return model
    except Exception as e:
        print(f"[FAIL] Could not load best.pt: {e}")
        print("       If your model used a custom fork, install that fork.")
        return None


def check_pickle():
    if not PICKLE_PATH.exists():
        print(f"[SKIP] {PICKLE_PATH} not found — will use defaults.")
        return {}
    try:
        with open(PICKLE_PATH, "rb") as f:
            data = pickle.load(f)
    except Exception as e:
        print(f"[FAIL] Could not unpickle: {e}")
        return {}

    if isinstance(data, dict):
        print("[OK] .pkl loaded as dict.")
        print(f"     Keys: {list(data.keys())}")
        # Try to extract common metric keys
        for k in ("precision", "recall", "mAP50", "mAP50-95", "map50",
                  "map50_95", "classes", "epochs", "imgsz"):
            if k in data:
                val = data[k]
                if isinstance(val, (int, float, str, list, dict)):
                    preview = val if not isinstance(val, dict) else list(val.keys())
                    print(f"     {k}: {preview}")
        return data
    print(f"[WARN] .pkl top-level is {type(data).__name__}, not dict.")
    return {}


def write_metadata(model, pickle_data: dict):
    """Write models/model_metadata.json — safe, human-readable, app-consumable."""
    payload = {
        "model_name": "YOLO Road Safety Model",
        "model_version": "1.0",
        "training_epochs": pickle_data.get("epochs") or 10,
        "image_size": pickle_data.get("imgsz") or 640,
        "classes": list(model.names.values()) if model else
                   ["With Helmet", "Without Helmet", "licence"],
        "precision": pickle_data.get("precision"),
        "recall": pickle_data.get("recall"),
        "map50": pickle_data.get("mAP50") or pickle_data.get("map50"),
        "map50_95": pickle_data.get("mAP50-95") or pickle_data.get("map50_95"),
        "confusion_matrix": pickle_data.get("confusion_matrix"),
    }
    METADATA_OUT.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(f"[OK] Wrote {METADATA_OUT.name}")


def main():
    print("── Verifying model ───────────────────────────────")
    model = check_model()
    print("\n── Verifying pickle ──────────────────────────────")
    pickle_data = check_pickle()
    print("\n── Writing metadata ──────────────────────────────")
    write_metadata(model, pickle_data)
    print("\nDone. If class names above differ from utils/constants.py,")
    print("edit utils/constants.py before running the app.")


if __name__ == "__main__":
    main()