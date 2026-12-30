from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QComboBox, QHBoxLayout, QLabel, QWidget

# A curated set of commonly used matplotlib colormaps -- perceptually uniform
# sequential (the defaults for scientific plotting), a couple of classic/misc
# ones widely used in geoscience tooling, and standard diverging/sequential
# options. Not matplotlib's full ~170-colormap registry, which would overwhelm
# this control; every name here is a real matplotlib colormap.
COMMON_COLORMAPS = [
    "viridis",
    "plasma",
    "inferno",
    "magma",
    "cividis",
    "turbo",
    "jet",
    "rainbow",
    "coolwarm",
    "RdBu",
    "RdBu_r",
    "seismic",
    "Spectral",
    "Greys",
    "YlOrRd",
    "terrain",
]

DEFAULT_COLORMAP = "viridis"


class ColormapSelector(QWidget):
    """Lets the researcher pick which matplotlib colormap shades the plot."""

    selection_changed = Signal(str)  # colormap name

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(QLabel("Colormap:"))
        self._combo = QComboBox(self)
        self._combo.addItems(COMMON_COLORMAPS)
        self._combo.setCurrentText(DEFAULT_COLORMAP)
        layout.addWidget(self._combo)
        self._combo.currentTextChanged.connect(self.selection_changed)

    def current_colormap(self) -> str:
        return self._combo.currentText()
