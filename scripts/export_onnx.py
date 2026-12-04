#!/usr/bin/env python3
"""One-time, dev-time export of the verified YOLO11n weights to ONNX. NOT used at runtime.

Needs torch, ultralytics, onnx and onnxslim (see backend/requirements-export.txt). The deployed image only
carries the resulting file and onnxruntime. Usage:

    python scripts/export_onnx.py --weights yolo11n.pt --out backend/models/yolo11n.onnx

The input weights are checked against the sha256 pinned in backend/Dockerfile.torch before export. The
output hash is printed and recorded in backend/models/yolo11n.onnx.sha256 (ONNX export is not guaranteed
to be byte-identical across torch/onnx versions, so the committed file plus its recorded hash is the
reference, not a rebuild).
"""

from __future__ import annotations

import argparse
import hashlib
import shutil
import sys
import tempfile
from pathlib import Path

PT_SHA256 = "0ebbc80d4a7680d14987a577cd21342b65ecfd94632bd9a8da63ae6417644ee1"


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--weights", required=True, type=Path)
    ap.add_argument("--out", default=Path("backend/models/yolo11n.onnx"), type=Path)
    ap.add_argument("--imgsz", default=640, type=int)
    ap.add_argument("--opset", default=17, type=int)
    args = ap.parse_args()

    if sha256(args.weights) != PT_SHA256:
        print("weights sha256 does not match the pinned value; refusing to export", file=sys.stderr)
        return 1
    from ultralytics import YOLO  # dev-time only

    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / "yolo11n.pt"
        shutil.copy(args.weights, src)
        produced = YOLO(str(src)).export(
            format="onnx", imgsz=args.imgsz, opset=args.opset, simplify=True, dynamic=False, half=False
        )
        args.out.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(produced, args.out)
    digest = sha256(args.out)
    args.out.with_name(args.out.name + ".sha256").write_text(f"{digest}  {args.out.name}\n")
    print(f"wrote {args.out} bytes={args.out.stat().st_size} sha256={digest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
