FROM python:3.11-slim
WORKDIR /app

# INSTALL_VISION=1 (default) builds the production image with the CPU YOLO11n detector (AGPL-3.0, see
# THIRD_PARTY_NOTICES.md). For a small image without it use: --build-arg INSTALL_VISION=0 --build-arg DEFAULT_DETECTOR=heuristic
ARG INSTALL_VISION=1
ARG DEFAULT_DETECTOR=yolo
ARG YOLO_WEIGHTS_URL=https://github.com/ultralytics/assets/releases/download/v8.3.0/yolo11n.pt
ARG YOLO_WEIGHTS_SHA256=0ebbc80d4a7680d14987a577cd21342b65ecfd94632bd9a8da63ae6417644ee1
ARG ULTRALYTICS_VERSION=8.4.226

COPY requirements.txt requirements-vision.txt ./
RUN pip install --no-cache-dir -r requirements.txt
RUN if [ "$INSTALL_VISION" = "1" ]; then \
      pip install --no-cache-dir --index-url https://download.pytorch.org/whl/cpu --extra-index-url https://pypi.org/simple torch==2.15.0 torchvision==0.29.2 \
      && pip install --no-cache-dir -r requirements-vision.txt \
      && pip install --no-cache-dir --no-deps ultralytics==${ULTRALYTICS_VERSION} \
      && mkdir -p /app/models \
      && python -c "import sys, urllib.request; urllib.request.urlretrieve(sys.argv[1], '/app/models/yolo11n.pt')" "$YOLO_WEIGHTS_URL" \
      && echo "$YOLO_WEIGHTS_SHA256  /app/models/yolo11n.pt" | sha256sum -c - ; \
    fi
COPY . .
RUN useradd --system --no-create-home ghost && chown -R ghost /app
USER ghost

# The weights are baked in and verified above. Strict mode makes a missing or broken detector stop the
# process at startup instead of silently using the heuristic stand-in. Ultralytics is kept offline.
ENV DETECTOR=${DEFAULT_DETECTOR} \
    YOLO_MODEL_PATH=/app/models/yolo11n.pt \
    DETECTOR_STRICT=true \
    YOLO_CONFIG_DIR=/tmp/ultralytics \
    MPLCONFIGDIR=/tmp/matplotlib \
    YOLO_OFFLINE=true \
    YOLO_AUTOINSTALL=false \
    YOLO_VERBOSE=false \
    PYTHONUNBUFFERED=1
# Apply migrations, then serve. Compose sets AUTO_CREATE_TABLES=false so Alembic is the only schema path.
# PORT is set by hosts such as Render; default 8000.
CMD ["sh", "-c", "alembic upgrade head && exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
