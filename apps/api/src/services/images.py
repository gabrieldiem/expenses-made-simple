"""Merchant logos: checked, squared and shrunk on upload, stored as a small PNG."""

import io

from PIL import Image, ImageOps, UnidentifiedImageError

from services.errors import ImageNotSupported, ImageTooLarge

MAX_UPLOAD_BYTES = 2 * 1024 * 1024
_FORMATS = {"PNG", "JPEG", "WEBP", "GIF"}
_SIZE = 128


def logo_png(data: bytes) -> bytes:
    """A 128×128 PNG of the picture, cropped to a square from its center."""
    if len(data) > MAX_UPLOAD_BYTES:
        raise ImageTooLarge(str(len(data)))
    try:
        with Image.open(io.BytesIO(data)) as image:
            if image.format not in _FORMATS:
                raise ImageNotSupported(str(image.format))
            square = ImageOps.fit(ImageOps.exif_transpose(image).convert("RGBA"), (_SIZE, _SIZE))
    except (UnidentifiedImageError, OSError, ValueError) as error:
        raise ImageNotSupported("unreadable") from error
    out = io.BytesIO()
    square.save(out, format="PNG", optimize=True)
    return out.getvalue()
