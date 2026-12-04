import json
import subprocess
import sys
from pathlib import Path

from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from conftest import make_image

FAKE_VALUE = "-".join(["sk", "super", "secret", "key", "1234567890"])  # built at runtime so the scanner stays clean


def post(client, data, name="room.png", ctype="image/png"):
    return client.post("/api/haunt", files={"file": (name, data, ctype)})


def test_health(client):
    assert client.get("/api/health").json() == {"status": "ok"}


def test_ready(client):
    r = client.get("/api/ready")
    assert r.status_code == 200
    assert r.json() == {"status": "ready", "detector": "heuristic", "detector_loaded": False, "strict": False}


def test_ready_reports_unmigrated_database():
    cfg = Settings(database_url="sqlite://", llm_api_key="", auto_create_tables=False)
    with TestClient(create_app(cfg)) as c:
        r = c.get("/api/ready")
    assert r.status_code == 503 and r.json() == {"status": "unavailable"}


def test_haunt_roundtrip(client):
    r = post(client, make_image())
    assert r.status_code == 200
    body = r.json()
    assert body["qa"]["passed"] and body["placements"] and body["scene"]["objects"]
    assert body["fallbacks"]["vision"] is False
    got = client.get(f"/api/scenes/{body['scene_id']}")
    assert got.status_code == 200 and got.json() == body


def test_same_image_same_scene(client):
    a, b = post(client, make_image()).json(), post(client, make_image()).json()
    assert a["objects"] == b["objects"] and a["placements"] == b["placements"]


def test_unknown_scene_404(client):
    assert client.get("/api/scenes/doesnotexist").status_code == 404


def test_invalid_uploads_rejected(client):
    assert post(client, b"hello world", "x.txt", "text/plain").status_code == 415
    assert post(client, b"").status_code == 400
    assert post(client, b"\x89PNG\r\n\x1a\nbroken").status_code == 400
    assert post(client, b"\xff\xd8\xff" + b"0" * (1024 * 1024 + 10), "big.jpg", "image/jpeg").status_code == 413
    assert post(client, make_image(size=(8, 8))).status_code == 400
    assert client.post("/api/haunt").status_code == 422


def test_content_type_header_is_not_trusted(client):
    assert post(client, b"not an image at all", "room.png", "image/png").status_code == 415


def test_default_room_endpoint(client):
    r = client.post("/api/haunt/default")
    assert r.status_code == 200 and r.json()["fallbacks"]["vision"] is True


class Boom:
    name = "boom"

    def detect(self, image):
        raise RuntimeError("no")


def test_vision_failure_over_api_gives_default_room(settings):
    with TestClient(create_app(settings, detector=Boom())) as c:
        body = post(c, make_image()).json()
    assert body["fallbacks"]["vision"] is True and len(body["objects"]) == 5


def test_narrative_failure_over_api_gives_fallback(settings):
    class Fail:
        name = "fail"

        def generate(self, o, p):
            raise RuntimeError("down")

    with TestClient(create_app(settings, provider=Fail())) as c:
        body = post(c, make_image()).json()
    assert body["fallbacks"]["narrative"] is True and len(body["story"]["text"].split()) >= 150


def test_no_api_key_in_any_response():
    cfg = Settings(database_url="sqlite://", llm_api_key=FAKE_VALUE, llm_base_url="http://127.0.0.1:1")
    with TestClient(create_app(cfg), raise_server_exceptions=False) as c:
        responses = [
            post(c, make_image()),  # LLM unreachable, falls back
            post(c, b"junk"),
            c.post("/api/haunt/default"),
            c.get("/api/health"),
            c.get("/api/scenes/x"),
            c.get("/openapi.json"),
        ]
        sid = responses[0].json()["scene_id"]
        responses.append(c.get(f"/api/scenes/{sid}"))
    for r in responses:
        assert FAKE_VALUE not in r.text and FAKE_VALUE not in json.dumps(dict(r.headers))
    assert FAKE_VALUE not in repr(cfg)


def test_unhandled_error_is_generic(settings, monkeypatch):
    import app.main as m

    monkeypatch.setattr(m, "run_crew", lambda *a, **k: (_ for _ in ()).throw(RuntimeError(FAKE_VALUE)))
    with TestClient(m.create_app(settings), raise_server_exceptions=False) as c:
        r = post(c, make_image())
    assert r.status_code == 500 and FAKE_VALUE not in r.text


def test_alembic_migration_matches_models(tmp_path):
    from sqlalchemy import create_engine, inspect

    db = tmp_path / "m.db"
    backend = Path(__file__).resolve().parents[1]
    subprocess.run(
        [sys.executable, "-m", "alembic", "-x", "unused=1", "-c", "alembic.ini", "-q", "upgrade", "head"],
        cwd=backend,
        check=True,
        env={"DATABASE_URL": f"sqlite:///{db}", "PATH": "/usr/bin:/bin"},
    )
    insp = inspect(create_engine(f"sqlite:///{db}"))
    assert {"uploads", "scenes", "stories"} <= set(insp.get_table_names())


def test_oversized_content_length_rejected_before_parsing(client):
    headers = {"content-type": "multipart/form-data; boundary=b"}
    r = client.post("/api/haunt", content=b"x" * (2 * 1024 * 1024), headers=headers)
    assert r.status_code == 413


def test_oversized_streamed_body_rejected():
    app = create_app(Settings(database_url="sqlite://", max_upload_mb=1))

    def chunks():
        for _ in range(40):
            yield b"x" * (64 * 1024)  # no content-length: chunked

    with TestClient(app) as c:
        r = c.post("/api/haunt", content=chunks(), headers={"content-type": "multipart/form-data; boundary=b"})
    assert r.status_code == 413


def test_rate_limit_returns_429_with_retry_after():
    app = create_app(Settings(database_url="sqlite://", max_upload_mb=1, rate_limit_per_minute=3))
    with TestClient(app) as c:
        codes = [c.post("/api/haunt/default").status_code for _ in range(5)]
        assert codes == [200, 200, 200, 429, 429]
        assert c.post("/api/haunt/default").headers["retry-after"] == "60"
        assert c.get("/api/health").status_code == 200  # reads are not limited


def test_rate_limit_keyed_by_forwarded_ip_only_from_trusted_proxy():
    def codes(trusted):
        app = create_app(Settings(database_url="sqlite://", rate_limit_per_minute=1, trusted_proxies=trusted))
        with TestClient(app) as c:  # TestClient peer is "testclient", not an IP
            ips = ("1.1.1.1", "2.2.2.2")
            return [c.post("/api/haunt/default", headers={"x-forwarded-for": ip}).status_code for ip in ips]

    assert codes(()) == [200, 429]
    assert codes(("1.2.3.4/32",)) == [200, 429]  # peer not trusted: header ignored


def test_client_key_trust_boundary():
    from app.limits import client_key, parse_trusted_proxies

    trusted = parse_trusted_proxies(["172.28.0.10/32", "10.0.0.0/8"])
    assert client_key("8.8.8.8", "1.1.1.1", trusted) == "8.8.8.8"  # spoof from untrusted peer ignored
    assert client_key("172.28.0.10", "1.1.1.1", trusted) == "1.1.1.1"  # trusted proxy honored
    assert client_key("172.28.0.10", "6.6.6.6, 1.1.1.1", trusted) == "1.1.1.1"  # right-most untrusted hop
    assert client_key("172.28.0.10", "6.6.6.6, 1.1.1.1, 10.1.1.1", trusted) == "1.1.1.1"  # trusted hops skipped
    assert client_key("172.28.0.10", "garbage", trusted) == "172.28.0.10"
    assert client_key("172.28.0.10", None, trusted) == "172.28.0.10"


def test_two_clients_get_separate_buckets_behind_trusted_proxy():
    from app.limits import RateLimiter, RateLimitMiddleware, parse_trusted_proxies

    limiter = RateLimiter(1)
    mw = RateLimitMiddleware(None, limiter, parse_trusted_proxies(["172.28.0.10"]))

    def key(xff):
        return mw._key({"client": ("172.28.0.10", 1), "headers": [(b"x-forwarded-for", xff.encode())]})

    assert limiter.allow(key("1.1.1.1"))
    assert limiter.allow(key("2.2.2.2"))
    assert not limiter.allow(key("9.9.9.9, 1.1.1.1"))  # caller-prepended hops do not change the bucket


def test_database_url_encodes_special_password(monkeypatch):
    from sqlalchemy.engine import make_url

    from app.config import Settings

    password = "p@ss:w/rd#1%2"
    for k in ("DATABASE_URL",):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setenv("POSTGRES_HOST", "db")
    monkeypatch.setenv("POSTGRES_USER", "ghost")
    monkeypatch.setenv("POSTGRES_PASSWORD", password)
    monkeypatch.setenv("POSTGRES_DB", "ghost")
    url = Settings.from_env().database_url
    parsed = make_url(url)
    assert parsed.password == password and parsed.host == "db" and parsed.database == "ghost"
    assert password not in url
    monkeypatch.setenv("DATABASE_URL", "")  # empty (as compose sets it) falls through to POSTGRES_*
    assert make_url(Settings.from_env().database_url).host == "db"


def test_rate_limiter_window_expires():
    from app.limits import RateLimiter

    rl = RateLimiter(2, window=10)
    assert rl.allow("a", 0) and rl.allow("a", 1) and not rl.allow("a", 2)
    assert rl.allow("a", 11)
    assert RateLimiter(0).allow("a")


def test_rate_limiter_caps_fresh_keys():
    from app import limits

    rl = limits.RateLimiter(5)
    for i in range(limits.MAX_KEYS + 50):
        assert rl.allow(f"k{i}", now=1.0)
    assert len(rl._hits) <= limits.MAX_KEYS


SECRET = "-".join(["test", "proxy", "token"])
AUTH = {"x-ghost-proxy-token": SECRET}


def _secured(**kw):
    return TestClient(create_app(Settings(database_url="sqlite://", proxy_shared_secret=SECRET, **kw)))


def test_proxy_token_required_on_api():
    with _secured() as c:
        assert c.post("/api/haunt/default").status_code == 403
        assert c.post("/api/haunt/default", headers={"x-ghost-proxy-token": "wrong"}).status_code == 403
        assert c.get("/api/scenes/abc").status_code == 403
        assert c.post("/api/haunt/default", headers=AUTH).status_code == 200


def test_health_and_ready_exempt_from_proxy_token():
    with _secured() as c:
        assert c.get("/api/health").status_code == 200
        assert c.get("/api/ready").status_code == 200


def test_client_ip_header_ignored_without_token():
    app = create_app(Settings(database_url="sqlite://", rate_limit_per_minute=1))  # no secret configured
    with TestClient(app) as c:
        codes = [
            c.post("/api/haunt/default", headers={"x-ghost-client-ip": ip}).status_code for ip in ("1.1.1.1", "2.2.2.2")
        ]
    assert codes == [200, 429]  # both fall into the socket peer's bucket


def test_valid_token_gives_separate_buckets_per_claimed_client():
    with _secured(rate_limit_per_minute=1) as c:

        def post(ip):
            return c.post("/api/haunt/default", headers={**AUTH, "x-ghost-client-ip": ip}).status_code

        assert [post("1.1.1.1"), post("2.2.2.2"), post("1.1.1.1")] == [200, 200, 429]
        assert post("not-an-ip") == 200  # invalid claim: bucket on the peer
        assert post("also bad") == 429


def test_global_rate_limit_spans_clients():
    with _secured(rate_limit_per_minute=100, global_rate_limit_per_minute=2) as c:
        codes = []
        for ip in ("1.1.1.1", "2.2.2.2", "3.3.3.3"):
            r = c.post("/api/haunt/default", headers={**AUTH, "x-ghost-client-ip": ip})
            codes.append(r.status_code)
        assert codes == [200, 200, 429]
        assert r.headers["retry-after"] == "60"
        assert c.get("/api/health").status_code == 200


def test_docs_hidden_when_secret_set_and_shown_otherwise():
    with TestClient(create_app(Settings(database_url="sqlite://", proxy_shared_secret=SECRET))) as c:
        assert c.get("/openapi.json").status_code == 404 and c.get("/docs").status_code == 404
    with TestClient(create_app(Settings(database_url="sqlite://"))) as c:
        assert c.get("/openapi.json").status_code == 200


def test_secret_not_in_settings_repr():
    assert SECRET not in repr(Settings(proxy_shared_secret=SECRET))


def test_public_backend_rejects_api_without_secret_and_hides_ready_details():
    cfg = Settings(database_url="sqlite://", proxy_shared_secret="topsecret")
    with TestClient(create_app(cfg)) as c:
        assert c.post("/api/haunt/default").status_code == 403
        assert c.post("/api/haunt/default", headers={"x-ghost-proxy-token": "wrong"}).status_code == 403
        assert c.get("/api/scenes/abc").status_code == 403
        assert c.get("/docs").status_code == 404 and c.get("/openapi.json").status_code == 404
        assert c.get("/api/health").json() == {"status": "ok"}
        assert c.get("/api/ready").json() == {"status": "ready"}
        ok = c.post("/api/haunt/default", headers={"x-ghost-proxy-token": "topsecret"})
        assert ok.status_code == 200
