from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QComboBox, QHBoxLayout, QLabel, QWidget

from uxview.data.models import Variable


class VariableSelector(QWidget):
    """Lists the plottable variables in the currently loaded dataset (FR-003)."""

    selection_changed = Signal(int)  # index into the most recent set_variables() list

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._variables: list[Variable] = []

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(QLabel("Variable:"))
        self._combo = QComboBox(self)
        layout.addWidget(self._combo)
        self._combo.currentIndexChanged.connect(self._on_index_changed)

    def set_variables(self, variables: list[Variable]) -> None:
        self._variables = list(variables)
        self._combo.blockSignals(True)
        self._combo.clear()
        self._combo.addItems([v.display_name for v in self._variables])
        if self._variables:
            self._combo.setCurrentIndex(0)
        self._combo.blockSignals(False)

    def current_variable(self) -> Variable | None:
        index = self._combo.currentIndex()
        if 0 <= index < len(self._variables):
            return self._variables[index]
        return None

    def _on_index_changed(self, index: int) -> None:
        if 0 <= index < len(self._variables):
            self.selection_changed.emit(index)
