"""Photo checking for stylisation (spec 07 requirement 22). In memory only: nothing is written.

The photo is decoded and re-encoded as a fresh PNG, which drops every kind of metadata (EXIF,
location, camera, embedded profiles and thumbnails). The result is limited in size.
"""

import io

from PIL import Image, ImageOps, UnidentifiedImageError

from app.errors import ApiError

MAX_BYTES = 4 * 1024 * 1024
MIN_SIDE = 64
MAX_SIDE = 4096
OUT_SIDE = 1024
ALLOWED = {"PNG", "JPEG", "WEBP"}

Image.MAX_IMAGE_PIXELS = MAX_SIDE * MAX_SIDE


def _bad(code: str, message: str) -> ApiError:
    return ApiError(code, message, 422)


def prepare(data: bytes) -> bytes:
    """A clean PNG (at most 1024 px a side) from an uploaded photo, or a typed 422."""
    if not data:
        raise _bad("photo_invalid", "The photo is empty.")
    if len(data) > MAX_BYTES:
        raise _bad("photo_too_large", "The photo is larger than 4 MB.")
    try:
        with Image.open(io.BytesIO(data)) as img:
            if img.format not in ALLOWED:
                raise _bad("photo_invalid", "Use a PNG, JPEG or WebP photo.")
            if img.width < MIN_SIDE or img.height < MIN_SIDE:
                raise _bad("photo_invalid", "The photo is too small.")
            if img.width > MAX_SIDE or img.height > MAX_SIDE:
                raise _bad("photo_invalid", "The photo is larger than 4096 pixels a side.")
            if getattr(img, "is_animated", False):
                raise _bad("photo_invalid", "Use a still photo.")
            img = ImageOps.exif_transpose(img)  # apply rotation first, then drop the tags
            img = img.convert("RGB")
            img.thumbnail((OUT_SIDE, OUT_SIDE))
            out = io.BytesIO()
            img.save(out, format="PNG")  # no `exif`, `icc_profile` or `pnginfo` passed
            return out.getvalue()
    except ApiError:
        raise
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError):
        raise _bad("photo_invalid", "That file could not be read as a photo.") from None
