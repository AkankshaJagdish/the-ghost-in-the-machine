"""Upload validation: size, magic bytes, decode, dimensions, bomb guard, metadata strip."""

from __future__ import annotations

import hashlib
import io
from dataclasses import dataclass

from PIL import Image, UnidentifiedImageError

from app.config import Settings

SIGNATURES: dict[str, tuple[bytes, ...]] = {
    "JPEG": (b"\xff\xd8\xff",),
    "PNG": (b"\x89PNG\r\n\x1a\n",),
    "WEBP": (b"RIFF",),
}


class UploadError(Exception):
    def __init__(self, status: int, message: str) -> None:
        super().__init__(message)
        self.status = status
        self.message = message


@dataclass(frozen=True)
class ValidatedImage:
    image: Image.Image
    format: str
    width: int
    height: int
    size_bytes: int
    sha256: str


def sniff_format(data: bytes) -> str | None:
    for fmt, sigs in SIGNATURES.items():
        if any(data.startswith(s) for s in sigs):
            if fmt == "WEBP" and data[8:12] != b"WEBP":
                return None
            return fmt
    return None


def validate_image(data: bytes, settings: Settings) -> ValidatedImage:
    if not data:
        raise UploadError(400, "Empty upload")
    if len(data) > settings.max_upload_bytes:
        raise UploadError(413, f"Image larger than {settings.max_upload_mb} MB")
    fmt = sniff_format(data)
    if fmt is None:
        raise UploadError(415, "Unsupported file type. Use JPEG, PNG, or WebP")
    prev = Image.MAX_IMAGE_PIXELS
    Image.MAX_IMAGE_PIXELS = settings.max_pixels
    try:
        probe = Image.open(io.BytesIO(data))
        width, height = probe.size  # header only, no pixel decode
        if width * height > settings.max_pixels:
            raise UploadError(413, "Image has too many pixels")
        if max(width, height) > settings.max_dimension:
            raise UploadError(413, f"Image side exceeds {settings.max_dimension}px")
        if min(width, height) < settings.min_dimension:
            raise UploadError(400, f"Image side below {settings.min_dimension}px")
        probe.verify()
        img = Image.open(io.BytesIO(data))
        img.load()
        # Keep pixels only: drop EXIF and other metadata. convert() returns one new pixel buffer, so a large
        # upload is held in memory twice (decoded original and this copy), not three times.
        clean = img.convert("RGB")
        clean.info = {}
        del img, probe
    except UploadError:
        raise
    except Image.DecompressionBombError as exc:
        raise UploadError(413, "Image rejected as a decompression bomb") from exc
    except (UnidentifiedImageError, OSError, SyntaxError, ValueError) as exc:
        raise UploadError(400, "Image is corrupt or unreadable") from exc
    finally:
        Image.MAX_IMAGE_PIXELS = prev
    return ValidatedImage(
        image=clean,
        format=fmt,
        width=width,
        height=height,
        size_bytes=len(data),
        sha256=hashlib.sha256(data).hexdigest(),
    )
