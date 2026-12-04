# Third-party notices

This file is documentation, not legal advice. Ask a lawyer before relying on it.

## This repository

The files in this repository are released under the MIT License ([LICENSE](LICENSE)). Whether to relicense them is a decision for the repository owner and has not been made here.

## Ultralytics YOLO11 (AGPL-3.0)

| Component | Where | License |
|---|---|---|
| `yolo11n.onnx` (exported from `yolo11n.pt`) | Committed at `backend/models/yolo11n.onnx` (sha256 `d5fdebff03b010f04f7545c15d963d494336f2e9483be64a386e16473194b2d6`), copied into the default backend image and checked at build | AGPL-3.0 (derived from the weights) |
| `yolo11n.pt` weights (sha256 `0ebbc80d4a7680d14987a577cd21342b65ecfd94632bd9a8da63ae6417644ee1`) | Source of the export; downloaded from the official Ultralytics assets release by `backend/Dockerfile.torch` only | AGPL-3.0 |
| `ultralytics` Python package, version 8.4.226 | Used by `scripts/export_onnx.py` and by the optional torch image (`backend/requirements-vision.txt`, `backend/Dockerfile.torch`). Not in the default runtime image | AGPL-3.0 |
| `scripts/export_onnx.py`, `OnnxYoloDetector` | Own code that exports and runs the model; it does not import ultralytics at runtime | MIT (repository license) |

Exporting the weights to ONNX does not remove the AGPL-3.0 obligations: the ONNX file is a converted form of the same trained weights and is treated here as covered by the same license. The default image no longer contains Ultralytics code, so the combined-work question is narrower than for the torch image, but the model is still AGPL-3.0 and is served to users over a network.

Ultralytics also sells an Enterprise License as an alternative to the AGPL. See [ultralytics.com/license](https://www.ultralytics.com/license).

### What this means for this project

- The default backend image bundles the AGPL-3.0 model (ONNX form); the torch fallback image also bundles and imports Ultralytics. Treat the deployed backend as AGPL-3.0 material and keep the Corresponding Source available. Whether a separately licensed program that only loads the model file forms a combined work with it is a legal question this document does not settle.
- AGPL-3.0 section 13 gives users who interact with the modified program over a network the right to receive its Corresponding Source. The complete source of this project is public at <https://github.com/AkankshaJagdish/the-ghost-in-the-machine>. The frontend footer links to it (`NEXT_PUBLIC_SOURCE_URL`, default is that URL). If you deploy a fork, point that variable at your fork.
- The Ultralytics code is not modified and the model is not retrained or fine-tuned. The AGPL license text ships inside the installed package and is available at <https://www.gnu.org/licenses/agpl-3.0.html>.
- The frontend is a separate program that talks to the backend over HTTP. This document does not decide whether it is part of the combined work. Treat the whole repository as source to be offered.

### What a commercial user needs

Either comply with the AGPL-3.0 (publish the Corresponding Source of the combined work to network users, keep notices, license that work under AGPL-3.0), or buy an Ultralytics Enterprise License. Alternatively run the backend with `DETECTOR=heuristic` and no model file, which ships no Ultralytics material, at the cost of detections that do not depend on the photo.

## Other dependencies

Runtime image (`backend/Dockerfile`): ONNX Runtime (MIT), NumPy (BSD-3-Clause), Pillow (HPND), FastAPI and Starlette (MIT / BSD-3-Clause), Uvicorn (BSD-3-Clause), SQLAlchemy and Alembic (MIT), psycopg (LGPL-3.0, used unmodified as a library), Pydantic (MIT), plus the Python base image. Dev and fallback only: PyTorch and torchvision (BSD-3-Clause), OpenCV (Apache-2.0), onnx (Apache-2.0), onnxslim (MIT). Frontend: Next.js, React and Three.js (MIT). The licenses above come from each project's published metadata as recalled by the author and were not machine-audited; check each package's own license file.
