"""Asset library and narrative templates, loaded from the Power data copied into the backend."""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

from app.config import DATA_DIR
from app.schemas import Asset


def load_assets(path: Path | None = None) -> list[Asset]:
    raw = json.loads((path or DATA_DIR / "library.json").read_text(encoding="utf-8"))
    return [Asset(**a) for a in raw["assets"]]


@lru_cache(maxsize=1)
def default_library() -> tuple[Asset, ...]:
    return tuple(load_assets())


@lru_cache(maxsize=1)
def load_templates() -> dict[str, Any]:
    return json.loads((DATA_DIR / "narrative.json").read_text(encoding="utf-8"))
