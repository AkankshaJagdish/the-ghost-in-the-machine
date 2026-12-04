"""Run the Vision Agent detector on one or more images and print detector name and detections.

Usage: python scripts/run_detector.py --detector yolo --yolo-model PATH img1.jpg img2.jpg
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))

from app.agents.vision import build_detector, run_vision
from PIL import Image


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--detector", default="auto", choices=["auto", "sam", "yolo", "onnx", "heuristic"]
    )
    ap.add_argument("--yolo-model", default="")
    ap.add_argument("--onnx-model", default="")
    ap.add_argument("--sam-model", default="")
    ap.add_argument("images", nargs="+")
    args = ap.parse_args()
    det = build_detector(args.sam_model, args.detector, args.yolo_model, onnx_model_path=args.onnx_model)
    print(f"detector={det.name}")
    for path in args.images:
        with Image.open(path) as im:
            res = run_vision(im.convert("RGB"), det)
        summary = [
            {
                "label": o.label,
                "conf": o.confidence,
                "bbox": [o.bbox.x, o.bbox.y, o.bbox.w, o.bbox.h],
            }
            for o in res.objects
        ]
        print(
            json.dumps(
                {
                    "image": Path(path).name,
                    "detector": res.detector,
                    "fallback": res.fallback,
                    "objects": summary,
                }
            )
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
