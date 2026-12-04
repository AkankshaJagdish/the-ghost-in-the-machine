"""Request body cap and per-client rate limit, applied before any image decoding."""

from __future__ import annotations

import time
from collections import defaultdict, deque
from threading import Lock

from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

# Multipart framing adds a little to the file itself.
OVERHEAD_BYTES = 64 * 1024
LIMITED_PATHS = ("/api/haunt", "/api/haunt/default")


class BodyLimitMiddleware:
    """Rejects POST bodies over `max_body` with 413, by content-length and by counting streamed bytes."""

    def __init__(self, app: ASGIApp, max_body: int) -> None:
        self.app = app
        self.max_body = max_body

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or scope["method"] != "POST":
            await self.app(scope, receive, send)
            return
        declared = dict(scope["headers"]).get(b"content-length")
        if declared is not None:
            try:
                too_big = int(declared) > self.max_body
            except ValueError:
                too_big = True
            if too_big:
                await self._reject(scope, receive, send)
                return
        seen = 0
        started = False
        rejected = False

        async def counted() -> Message:
            nonlocal seen, rejected
            message = await receive()
            if message["type"] == "http.request":
                seen += len(message.get("body", b""))
                if seen > self.max_body:
                    # Answer 413 now; whatever the app does with the aborted read is discarded.
                    if not started and not rejected:
                        rejected = True
                        await self._reject(scope, receive, send)
                    raise _TooLarge
            return message

        async def tracking_send(message: Message) -> None:
            nonlocal started
            if rejected:
                return
            if message["type"] == "http.response.start":
                started = True
            await send(message)

        try:
            await self.app(scope, counted, tracking_send)
        except _TooLarge:
            pass

    async def _reject(self, scope: Scope, receive: Receive, send: Send) -> None:
        response = JSONResponse(status_code=413, content={"detail": "Upload is too large"})
        await response(scope, receive, send)


class _TooLarge(Exception):
    pass


class RateLimiter:
    """Sliding one-minute window per client key. In memory, so per process. `limit` of 0 disables it."""

    def __init__(self, limit: int, window: float = 60.0) -> None:
        self.limit = limit
        self.window = window
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = Lock()

    def allow(self, key: str, now: float | None = None) -> bool:
        if self.limit <= 0:
            return True
        t = time.monotonic() if now is None else now
        with self._lock:
            hits = self._hits[key]
            while hits and hits[0] <= t - self.window:
                hits.popleft()
            if len(hits) >= self.limit:
                return False
            hits.append(t)
            if len(self._hits) > 10_000:
                for k in [k for k, v in self._hits.items() if not v or v[-1] <= t - self.window]:
                    del self._hits[k]
            return True


class RateLimitMiddleware:
    def __init__(self, app: ASGIApp, limiter: RateLimiter, trust_forwarded: bool) -> None:
        self.app = app
        self.limiter = limiter
        self.trust_forwarded = trust_forwarded

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "http" and scope["method"] == "POST" and scope["path"] in LIMITED_PATHS:
            if not self.limiter.allow(self._key(scope)):
                response = JSONResponse(
                    status_code=429,
                    content={"detail": "Too many requests. The ghosts need a moment."},
                    headers={"Retry-After": str(int(self.limiter.window))},
                )
                await response(scope, receive, send)
                return
        await self.app(scope, receive, send)

    def _key(self, scope: Scope) -> str:
        if self.trust_forwarded:
            fwd = dict(scope["headers"]).get(b"x-forwarded-for")
            if fwd:
                return fwd.decode("latin-1").split(",")[0].strip()
        client = scope.get("client")
        return client[0] if client else "unknown"
