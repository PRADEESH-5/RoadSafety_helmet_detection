"""
scripts/test_detection.py — Phase 3 acceptance test.

Usage:
    # 1. Test on a single image
    python -m scripts.test_detection --image path/to/test.jpg

    # 2. Test on a video
    python -m scripts.test_detection --video path/to/test.mp4

    # 3. Run built-in health check only
    python -m scripts.test_detection --health

Outputs are written to uploads/processed/ so you can open them.
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from services import get_model_service, detect_image, detect_video


def health():
    print("== Model health ==")
    svc = get_model_service()
    print(json.dumps(svc.health(), indent=2, default=str))
    return 0 if svc.health().get("loaded") else 1


def run_image(path: str):
    out = ROOT / "uploads" / "processed" / f"test_{Path(path).stem}.jpg"
    print(f"Running detection on {path} ...")
    r = detect_image(str(path), str(out), conf_threshold=0.25)
    print(json.dumps(r, indent=2, default=str))
    if r["success"]:
        print(f"\n[OK] Annotated image saved: {out}")
        print(f"     Helmets={r['helmet_count']}  "
              f"NoHelmets={r['no_helmet_count']}  "
              f"Licence={r['licence_count']}  "
              f"Total={r['total_detections']}  "
              f"AvgConf={r['average_confidence']:.2%}  "
              f"Time={r['processing_time']:.2f}s")
        return 0
    print(f"\n[FAIL] {r['error']}")
    return 1


def run_video(path: str):
    out = ROOT / "uploads" / "processed" / f"test_{Path(path).stem}.mp4"
    print(f"Running detection on video {path} (this can take a while)...")
    r = detect_video(str(path), str(out), conf_threshold=0.25, frame_stride=2)
    print(json.dumps({k: v for k, v in r.items() if k != "detections"},
                     indent=2, default=str))
    if r["success"]:
        print(f"\n[OK] Annotated video saved: {out}")
        print(f"     Peak helmets={r['helmet_count']}  "
              f"Peak no-helmets={r['no_helmet_count']}  "
              f"Peak licence={r['licence_count']}  "
              f"Frames processed={r['frames_processed']}/{r['frames_total']}  "
              f"Time={r['processing_time']:.1f}s")
        return 0
    print(f"\n[FAIL] {r['error']}")
    return 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--image", help="Path to test image")
    ap.add_argument("--video", help="Path to test video")
    ap.add_argument("--health", action="store_true", help="Model health only")
    args = ap.parse_args()

    if args.health:
        sys.exit(health())
    if args.image:
        sys.exit(run_image(args.image))
    if args.video:
        sys.exit(run_video(args.video))
    ap.print_help()
    sys.exit(2)


if __name__ == "__main__":
    main()