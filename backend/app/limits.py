"""Request body cap and per-client rate limit, applied before any image decoding."""

from __future__ import annotations

import hmac
import ipaddress
import time
from collections import defaultdict, deque
from threading import Lock

from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

# Multipart framing adds a little to the file itself.
OVERHEAD_BYTES = 64 * 1024
MAX_KEYS = 10_000
LIMITED_PATHS = ("/api/haunt", "/api/haunt/default")
EXEMPT_GET_PATHS = ("/api/health", "/api/ready")
TOKEN_HEADER = b"x-ghost-proxy-token"
CLIENT_HEADER = b"x-ghost-client-ip"
TRUSTED_SCOPE_KEY = "ghost_proxy_trusted"


class ProxyAuthMiddleware:
    """Requires the shared secret on /api/* so only the frontend proxy can name a client address.

    GET /api/health and /api/ready stay open for platform probes. CORS preflights pass through. With an empty
    secret this does nothing and no request is marked trusted.
    """

    def __init__(self, app: ASGIApp, secret: str) -> None:
        self.app = app
        self.secret = secret.encode()

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or not self.secret:
            await self.app(scope, receive, send)
            return
        path, method = scope["path"], scope["method"]
        given = dict(scope["headers"]).get(TOKEN_HEADER, b"")
        if method == "GET" and path in EXEMPT_GET_PATHS:
            # Open for platform probes. A valid token only unlocks the detailed /api/ready body.
            if hmac.compare_digest(given, self.secret):
                scope[TRUSTED_SCOPE_KEY] = True
            await self.app(scope, receive, send)
            return
        if not path.startswith("/api/") or method == "OPTIONS":
            await self.app(scope, receive, send)
            return
        if not hmac.compare_digest(given, self.secret):
            response = JSONResponse(status_code=403, content={"detail": "Forbidden"})
            await response(scope, receive, send)
            return
        scope[TRUSTED_SCOPE_KEY] = True
        await self.app(scope, receive, send)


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
            if len(self._hits) > MAX_KEYS:
                for k in [k for k, v in self._hits.items() if not v or v[-1] <= t - self.window]:
                    del self._hits[k]
                # Still over the cap with all-fresh keys: drop the oldest (dicts keep insertion order).
                # This runs once per MAX_KEYS // 10 new keys, not per request, because it frees that many slots.
                excess = len(self._hits) - (MAX_KEYS - MAX_KEYS // 10)
                for k in list(self._hits)[: max(excess, 0)]:
                    del self._hits[k]
            return True


Network = ipaddress.IPv4Network | ipaddress.IPv6Network


def parse_trusted_proxies(entries: tuple[str, ...] | list[str]) -> tuple[Network, ...]:
    """Parses CIDRs or bare IPs. Raises ValueError on a bad entry so a typo fails at startup, not open."""
    return tuple(ipaddress.ip_network(e.strip(), strict=False) for e in entries if e.strip())


def _parse_ip(text: str) -> ipaddress.IPv4Address | ipaddress.IPv6Address | None:
    try:
        return ipaddress.ip_address(text.strip())
    except ValueError:
        return None


def client_key(peer: str | None, forwarded_for: str | None, trusted: tuple[Network, ...]) -> str:
    """Client identity for rate limiting.

    X-Forwarded-For is read only when the direct peer is a trusted proxy. The header is then walked from the
    right, skipping trusted proxies, and the first other hop is the client. Anything to its left is caller
    supplied and ignored.
    """
    peer_ip = _parse_ip(peer or "")
    if peer_ip is None:
        return peer or "unknown"
    if not forwarded_for or not any(peer_ip in n for n in trusted):
        return str(peer_ip)
    for hop in reversed(forwarded_for.split(",")):
        ip = _parse_ip(hop)
        if ip is None:
            return str(peer_ip)  # malformed header: do not guess
        if not any(ip in n for n in trusted):
            return str(ip)
    return str(peer_ip)


class RateLimitMiddleware:
    def __init__(
        self,
        app: ASGIApp,
        limiter: RateLimiter,
        trusted_proxies: tuple[Network, ...] = (),
        global_limiter: RateLimiter | None = None,
    ) -> None:
        self.app = app
        self.limiter = limiter
        self.trusted = trusted_proxies
        self.global_limiter = global_limiter

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "http" and scope["method"] == "POST" and scope["path"] in LIMITED_PATHS:
            allowed = self.limiter.allow(self._key(scope)) and (
                self.global_limiter is None or self.global_limiter.allow("global")
            )
            if not allowed:
                response = JSONResponse(
                    status_code=429,
                    content={"detail": "Too many requests. The ghosts need a moment."},
                    headers={"Retry-After": str(int(self.limiter.window))},
                )
                await response(scope, receive, send)
                return
        await self.app(scope, receive, send)

    def _key(self, scope: Scope) -> str:
        client = scope.get("client")
        peer = client[0] if client else None
        headers = dict(scope["headers"])
        if scope.get(TRUSTED_SCOPE_KEY):
            # A valid shared secret proves the frontend proxy sent this, so its single address header is believed.
            claimed = headers.get(CLIENT_HEADER)
            ip = _parse_ip(claimed.decode("latin-1")) if claimed else None
            if ip:
                return str(ip)
        fwd = headers.get(b"x-forwarded-for")
        return client_key(peer, fwd.decode("latin-1") if fwd else None, self.trusted)
