from __future__ import annotations

from PySide6.QtGui import QImage, QPixmap
from PySide6.QtWidgets import QLabel, QWidget

_WIDTH = 110


class ColorbarView(QLabel):
    """Displays a rendered, tick-labeled colorbar image (render/colorbar.py)."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFixedWidth(_WIDTH)

    def display_colorbar(self, image: QImage) -> None:
        self.setPixmap(QPixmap.fromImage(image))
