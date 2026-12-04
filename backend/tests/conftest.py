import io

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app.config import Settings
from app.main import create_app


def make_image(
    fmt: str = "PNG", size: tuple[int, int] = (320, 240), color: tuple[int, int, int] = (40, 30, 60)
) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", size, color).save(buf, format=fmt)
    return buf.getvalue()


@pytest.fixture
def settings() -> Settings:
    return Settings(database_url="sqlite://", max_upload_mb=1, llm_api_key="")


@pytest.fixture
def client(settings: Settings):
    with TestClient(create_app(settings)) as c:
        yield c
