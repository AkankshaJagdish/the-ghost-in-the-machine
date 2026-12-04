"""Write a scene through the real API code against the configured database, then read it back.

Usage (from backend/, with POSTGRES_* or DATABASE_URL pointing at a migrated database):
    ../.venv/bin/python ../scripts/pg_readwrite_check.py
Prints the dialect, driver and a PASS/FAIL line. Never prints the password.
"""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))

from app.config import Settings
from app.db import make_engine
from app.main import create_app
from fastapi.testclient import TestClient
from sqlalchemy import text


def main() -> int:
    os.environ["AUTO_CREATE_TABLES"] = "false"
    cfg = Settings.from_env()
    engine = make_engine(cfg.database_url)
    print(f"dialect={engine.dialect.name} driver={engine.dialect.driver}")
    with engine.connect() as conn:
        print("alembic_version=" + str(conn.execute(text("select version_num from alembic_version")).scalar()))
    client = TestClient(create_app(cfg))
    created = client.post("/api/haunt/default")
    if created.status_code != 200:
        print(f"FAIL write status={created.status_code}")
        return 1
    scene_id = created.json()["scene_id"]
    fetched = client.get(f"/api/scenes/{scene_id}")
    with engine.connect() as conn:
        stories = conn.execute(text("select count(*) from stories where scene_id = :s"), {"s": scene_id}).scalar()
    ok = fetched.status_code == 200 and fetched.json()["scene_id"] == scene_id and stories == 1
    print(f"{'PASS' if ok else 'FAIL'} scene_id={scene_id} read_status={fetched.status_code} stories={stories}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
