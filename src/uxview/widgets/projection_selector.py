from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QComboBox, QHBoxLayout, QLabel, QWidget

from uxview.render.projection import COMMON_PROJECTIONS, DEFAULT_PROJECTION


class ProjectionSelector(QWidget):
    """Lets the researcher pick which map projection reprojects the plot."""

    selection_changed = Signal(str)  # projection name

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(QLabel("Projection:"))
        self._combo = QComboBox(self)
        self._combo.addItems(COMMON_PROJECTIONS)
        self._combo.setCurrentText(DEFAULT_PROJECTION)
        layout.addWidget(self._combo)
        self._combo.currentTextChanged.connect(self.selection_changed)

    def current_projection(self) -> str:
        return self._combo.currentText()
