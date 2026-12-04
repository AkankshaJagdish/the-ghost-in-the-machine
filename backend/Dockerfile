# Slim runtime image: ONNX Runtime CPU + the committed, sha256-checked YOLO11n ONNX model. No torch, no
# ultralytics. The model is exported once by scripts/export_onnx.py (see docs/DEPLOYMENT.md).
# YOLO11n and its ONNX export are AGPL-3.0 (see THIRD_PARTY_NOTICES.md). The heavy torch image is
# backend/Dockerfile.torch (build with: -f backend/Dockerfile.torch backend).
FROM python:3.11-slim
WORKDIR /app

ARG ONNX_SHA256=d5fdebff03b010f04f7545c15d963d494336f2e9483be64a386e16473194b2d6

COPY requirements.txt constraints.txt ./
RUN pip install --no-cache-dir -c constraints.txt -r requirements.txt
COPY . .
RUN echo "$ONNX_SHA256  /app/models/yolo11n.onnx" | sha256sum -c - \
    && useradd --system --no-create-home ghost && chown -R ghost /app
USER ghost

# Strict mode makes a missing or broken model stop the process at startup instead of silently using the
# heuristic stand-in. MALLOC_ARENA_MAX keeps glibc from reserving a heap arena per thread.
# MAX_PIXELS caps decoded upload size (memory); 16 MP is above any normal phone photo downscale target.
ENV DETECTOR=onnx \
    ONNX_MODEL_PATH=/app/models/yolo11n.onnx \
    DETECTOR_STRICT=true \
    MAX_PIXELS=16000000 \
    MALLOC_ARENA_MAX=2 \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1
# Free web services have no pre-deploy command, so migrations run at start. `alembic upgrade head` is
# idempotent. PORT is set by hosts such as Render; default 8000.
CMD ["sh", "-c", "alembic upgrade head && exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
