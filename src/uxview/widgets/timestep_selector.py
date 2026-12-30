from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QComboBox, QHBoxLayout, QLabel, QWidget

from uxview.data.models import TimeStep


class TimeStepSelector(QWidget):
    """Lists the available time steps in the currently loaded dataset (FR-004).

    When the dataset has exactly one time step, the control still shows that one
    entry but is disabled, so it clearly reads as "only one time step available"
    rather than an empty or broken widget (spec.md, User Story 2, Acceptance
    Scenario #3).
    """

    selection_changed = Signal(int)  # index into the most recent set_time_steps() list

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._time_steps: list[TimeStep] = []

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(QLabel("Time Step:"))
        self._combo = QComboBox(self)
        layout.addWidget(self._combo)
        self._combo.currentIndexChanged.connect(self._on_index_changed)

    def set_time_steps(self, time_steps: list[TimeStep]) -> None:
        self._time_steps = list(time_steps)
        self._combo.blockSignals(True)
        self._combo.clear()
        self._combo.addItems([t.label for t in self._time_steps])
        if self._time_steps:
            self._combo.setCurrentIndex(0)
        self._combo.blockSignals(False)
        self._combo.setEnabled(len(self._time_steps) > 1)

    def current_time_step(self) -> TimeStep | None:
        index = self._combo.currentIndex()
        if 0 <= index < len(self._time_steps):
            return self._time_steps[index]
        return None

    def _on_index_changed(self, index: int) -> None:
        if 0 <= index < len(self._time_steps):
            self.selection_changed.emit(index)
