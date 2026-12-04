import io
import struct
import zlib

import pytest
from PIL import Image

from app.config import Settings
from app.validation import UploadError, sniff_format, validate_image
from conftest import make_image

S = Settings(max_upload_mb=1)


def test_valid_formats():
    for fmt in ("PNG", "JPEG", "WEBP"):
        v = validate_image(make_image(fmt), S)
        assert v.format == {"PNG": "PNG", "JPEG": "JPEG", "WEBP": "WEBP"}[fmt]
        assert (v.width, v.height) == (320, 240)


@pytest.mark.parametrize(
    ("data", "status"),
    [
        (b"", 400),
        (b"GIF89a" + b"0" * 100, 415),
        (b"<html>not an image</html>", 415),
        (b"\x89PNG\r\n\x1a\n" + b"garbage", 400),
        (b"\xff\xd8\xff" + b"truncated", 400),
        (b"RIFF0000WAVE" + b"0" * 50, 415),
    ],
)
def test_rejects_bad_input(data, status):
    with pytest.raises(UploadError) as e:
        validate_image(data, S)
    assert e.value.status == status


def test_rejects_oversize():
    with pytest.raises(UploadError) as e:
        validate_image(b"\x89PNG\r\n\x1a\n" + b"0" * (1024 * 1024 + 1), S)
    assert e.value.status == 413


def test_rejects_tiny_dimensions():
    with pytest.raises(UploadError) as e:
        validate_image(make_image(size=(10, 10)), S)
    assert e.value.status == 400


def test_rejects_huge_dimensions_before_decoding():
    # A tiny PNG whose header claims a huge canvas must be rejected from the header alone.
    def chunk(tag: bytes, body: bytes) -> bytes:
        return struct.pack(">I", len(body)) + tag + body + struct.pack(">I", zlib.crc32(tag + body))

    ihdr = struct.pack(">IIBBBBB", 30000, 30000, 8, 2, 0, 0, 0)
    data = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(b"\0" * 10)) + chunk(b"IEND", b"")
    with pytest.raises(UploadError) as e:
        validate_image(data, S)
    assert e.value.status == 413


def test_pixel_cap():
    small = Settings(max_pixels=1000)
    with pytest.raises(UploadError) as e:
        validate_image(make_image(size=(320, 240)), small)
    assert e.value.status == 413


def test_strips_exif():
    img = Image.new("RGB", (64, 64), (1, 2, 3))
    exif = Image.Exif()
    exif[0x010F] = "SecretCamera"
    buf = io.BytesIO()
    img.save(buf, format="JPEG", exif=exif)
    assert b"SecretCamera" in buf.getvalue()
    v = validate_image(buf.getvalue(), S)
    out = io.BytesIO()
    v.image.save(out, format="PNG")
    assert b"SecretCamera" not in out.getvalue()
    assert not v.image.getexif()


def test_sniff_webp_requires_webp_tag():
    assert sniff_format(b"RIFF\0\0\0\0WAVE") is None
