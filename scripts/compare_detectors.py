#!/usr/bin/env python3
"""Compare the ONNX detector with the torch YOLO detector on the same images (dev-time; needs both stacks).

    python scripts/compare_detectors.py --pt yolo11n.pt --onnx backend/models/yolo11n.onnx img1.jpg img2.jpg
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))

from app.agents.vision import OnnxYoloDetector, YoloDetector
from PIL import Image


def iou(a, b) -> float:
    ax2, ay2, bx2, by2 = a.x + a.w, a.y + a.h, b.x + b.w, b.y + b.h
    iw, ih = max(0.0, min(ax2, bx2) - max(a.x, b.x)), max(0.0, min(ay2, by2) - max(a.y, b.y))
    inter = iw * ih
    return inter / (a.w * a.h + b.w * b.h - inter + 1e-9)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pt", required=True)
    ap.add_argument("--onnx", required=True)
    ap.add_argument("images", nargs="+")
    args = ap.parse_args()
    torch_det, onnx_det = YoloDetector(args.pt), OnnxYoloDetector(args.onnx)
    for path in args.images:
        img = Image.open(path).convert("RGB")
        a, b = torch_det.detect(img), onnx_det.detect(img)
        print(f"== {Path(path).name}  torch={len(a)} onnx={len(b)}")
        used: set[int] = set()
        for o in a:
            best, best_i = 0.0, -1
            for j, p in enumerate(b):
                if j in used or p.label != o.label:
                    continue
                v = iou(o.bbox, p.bbox)
                if v > best:
                    best, best_i = v, j
            if best_i >= 0:
                used.add(best_i)
                p = b[best_i]
                print(f"  {o.label:6} torch conf={o.confidence:.3f} onnx conf={p.confidence:.3f} IoU={best:.3f}")
            else:
                print(f"  {o.label:6} torch conf={o.confidence:.3f} NO ONNX MATCH")
        for j, p in enumerate(b):
            if j not in used:
                print(f"  {p.label:6} onnx-only conf={p.confidence:.3f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
