from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QComboBox, QHBoxLayout, QLabel, QWidget

from uxview.render.models import DEFAULT_RENDER_MODE, RenderMode


class RenderModeSelector(QWidget):
    """Lets the researcher choose whether cells are drawn as polygons or points."""

    selection_changed = Signal(object)  # RenderMode

    def __init__(
        self, parent: QWidget | None = None, initial: RenderMode = DEFAULT_RENDER_MODE
    ) -> None:
        super().__init__(parent)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(QLabel("Render:"))
        self._combo = QComboBox(self)
        self._combo.addItems([mode.value for mode in RenderMode])
        self._combo.setCurrentText(initial.value)
        layout.addWidget(self._combo)
        self._combo.currentTextChanged.connect(
            lambda text: self.selection_changed.emit(RenderMode(text))
        )

    def current_render_mode(self) -> RenderMode:
        return RenderMode(self._combo.currentText())
