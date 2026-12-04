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
