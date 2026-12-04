#!/usr/bin/env python3
"""Latency and memory probe for a running backend. Standard library plus Pillow only.

Run it inside the backend container so /proc/1 is the server process (uvicorn is PID 1 in the image):

    podman cp scripts/bench_client.py NAME:/tmp/ && podman exec -e GHOST_TOKEN=... NAME python /tmp/bench_client.py \
        IMG1 IMG2 ...

Prints per-request latency and the server's VmHWM (peak resident set) after each stage. Never prints the token.
"""

from __future__ import annotations

import io
import json
import os
import statistics
import sys
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path

BASE = os.environ.get("BASE", "http://127.0.0.1:8000")
TOKEN = os.environ.get("GHOST_TOKEN", "")
PID = os.environ.get("SERVER_PID", "1")


def mem() -> str:
    out = {}
    with open(f"/proc/{PID}/status") as fh:
        for line in fh:
            if line.startswith(("VmHWM", "VmRSS")):
                k, v = line.split(":")
                out[k] = int(v.split()[0]) // 1024
    return f"peak(VmHWM)={out['VmHWM']} MB now(VmRSS)={out['VmRSS']} MB"


def post(data: bytes, ctype: str = "image/jpeg") -> tuple[int, dict, float]:
    b = uuid.uuid4().hex
    head = f'--{b}\r\nContent-Disposition: form-data; name="file"; filename="x"\r\nContent-Type: {ctype}\r\n\r\n'
    body = head.encode() + data + f"\r\n--{b}--\r\n".encode()
    headers = {"Content-Type": f"multipart/form-data; boundary={b}"}
    if TOKEN:
        headers["x-ghost-proxy-token"] = TOKEN
    req = urllib.request.Request(BASE + "/api/haunt", body, headers)
    t = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=300) as r:
            code, payload = r.status, json.load(r)
    except urllib.error.HTTPError as e:
        code, payload = e.code, json.loads(e.read() or b"{}")
    return code, payload, time.perf_counter() - t


def noise_jpeg(side: int, limit: int) -> bytes:
    from PIL import Image

    img = Image.frombytes("RGB", (side, side), os.urandom(side * side * 3))
    for q in (30, 20, 10, 5, 1):
        buf = io.BytesIO()
        img.save(buf, "JPEG", quality=q)
        if buf.tell() <= limit:
            return buf.getvalue()
    raise SystemExit("could not build a noise JPEG under the limit")


def main() -> int:
    print("start:", mem())
    for path in sys.argv[1:]:
        data = Path(path).read_bytes()
        lat, last = [], {}
        for _ in range(int(os.environ.get("N", "5"))):
            code, last, dt = post(data)
            assert code == 200, (code, last)
            lat.append(dt)
        labels = sorted(o["label"] for o in last["objects"])
        print(
            f"{os.path.basename(path)}: n={len(lat)} first={lat[0]:.2f}s median={statistics.median(lat):.2f}s "
            f"max={max(lat):.2f}s fallback_vision={last['fallbacks']['vision']} labels={labels}"
        )
    print("after normal images:", mem())
    side = int(os.environ.get("BIG_SIDE", "4000"))
    big = noise_jpeg(side, 8 * 1024 * 1024 - 4096)
    code, payload, dt = post(big)
    print(f"max-size upload {side}x{side} px, {len(big) / 1048576:.2f} MB: HTTP {code} in {dt:.2f}s", end=" ")
    if code == 200:
        print(f"fallback_vision={payload['fallbacks']['vision']} objects={len(payload['objects'])}")
    else:
        print(payload.get("detail"))
    print("after max-size upload:", mem())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
