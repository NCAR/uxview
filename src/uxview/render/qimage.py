from __future__ import annotations

from PIL import Image
from PySide6.QtGui import QImage


def to_qimage(pil_image: Image.Image) -> QImage:
    """Convert a PIL image to a QImage, preserving pixel dimensions exactly.

    Returns an owned copy (`.copy()`) rather than a view over the PIL buffer, so the
    QImage stays valid regardless of the source PIL image's lifetime.
    """
    rgba = pil_image.convert("RGBA")
    buf = rgba.tobytes("raw", "RGBA")
    image = QImage(buf, rgba.width, rgba.height, QImage.Format.Format_RGBA8888)
    return image.copy()
