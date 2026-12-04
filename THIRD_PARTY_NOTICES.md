# Third-party notices

This file is documentation, not legal advice. Ask a lawyer before relying on it.

## This repository

The files in this repository are released under the MIT License ([LICENSE](LICENSE)). Whether to relicense them is a decision for the repository owner and has not been made here.

## Ultralytics YOLO (AGPL-3.0)

| Component | Where | License |
|---|---|---|
| `ultralytics` Python package, version 8.4.226 | Installed unmodified in the backend image (`backend/requirements-vision.txt`, `backend/Dockerfile`) | AGPL-3.0 |
| `yolo11n.pt` weights | Downloaded at image build time from the official Ultralytics assets release and checked against a pinned sha256 | AGPL-3.0 |

Ultralytics also sells an Enterprise License as an alternative to the AGPL. See [ultralytics.com/license](https://www.ultralytics.com/license).

### What this means for this project

- The deployed backend image bundles and imports Ultralytics, so the combined backend work is conveyed under AGPL-3.0 terms.
- AGPL-3.0 section 13 gives users who interact with the modified program over a network the right to receive its Corresponding Source. The complete source of this project is public at <https://github.com/AkankshaJagdish/the-ghost-in-the-machine>. The frontend footer links to it (`NEXT_PUBLIC_SOURCE_URL`, default is that URL). If you deploy a fork, point that variable at your fork.
- The Ultralytics code is not modified. The AGPL license text ships inside the installed package and is available at <https://www.gnu.org/licenses/agpl-3.0.html>.
- The frontend is a separate program that talks to the backend over HTTP. This document does not decide whether it is part of the combined work. Treat the whole repository as source to be offered.

### What a commercial user needs

Either comply with the AGPL-3.0 (publish the Corresponding Source of the combined work to network users, keep notices, license that work under AGPL-3.0), or buy an Ultralytics Enterprise License. Alternatively run the backend with `DETECTOR=heuristic` and build with `INSTALL_VISION=0`, which ships no Ultralytics code or weights, at the cost of detections that do not depend on the photo.

## Other dependencies

PyTorch and torchvision (BSD-3-Clause), OpenCV (Apache-2.0), FastAPI, SQLAlchemy, Pillow and the Next.js and Three.js stack use permissive licenses. See each package's own license file.
