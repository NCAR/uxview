from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtGui import QPixmap, QWheelEvent
from PySide6.QtWidgets import QGraphicsPixmapItem, QGraphicsScene, QGraphicsView

from uxview.render.models import RasterResult

Extent = tuple[tuple[float, float], tuple[float, float]]

_ZOOM_IN_FACTOR = 0.8
_ZOOM_OUT_FACTOR = 1.0 / _ZOOM_IN_FACTOR


def compute_zoomed_extent(
    x_range: tuple[float, float],
    y_range: tuple[float, float],
    viewport_width: int,
    viewport_height: int,
    cursor_x: float,
    cursor_y: float,
    factor: float,
) -> Extent:
    """New (x_range, y_range) after zooming by `factor`, keeping the data-space
    point under the cursor at the same screen position (FR-006).

    `factor < 1` zooms in (narrower range); `factor > 1` zooms out. Screen `cursor_y`
    is measured from the top (Qt convention); data `y` increases upward, matching how
    datashader/PIL render rows (research.md §4 / spec.md FR-006).
    """
    x0, x1 = x_range
    y0, y1 = y_range
    fx = cursor_x / viewport_width
    fy = cursor_y / viewport_height

    data_x = x0 + fx * (x1 - x0)
    data_y = y1 - fy * (y1 - y0)

    new_width = (x1 - x0) * factor
    new_height = (y1 - y0) * factor

    new_x_range = (data_x - fx * new_width, data_x + (1 - fx) * new_width)
    new_y_range = (data_y - (1 - fy) * new_height, data_y + fy * new_height)
    return new_x_range, new_y_range


def fit_aspect_ratio(
    x_range: tuple[float, float],
    y_range: tuple[float, float],
    viewport_width: int,
    viewport_height: int,
) -> Extent:
    """Pad the shorter data-space dimension so the extent's aspect ratio matches
    the viewport's pixel aspect ratio, keeping the extent centered.

    Without this, `rasterize()`'s `datashader.Canvas` maps `x_range`/`y_range`
    onto `plot_width`/`plot_height` independently, silently stretching the data
    to fill whatever rectangle the widget happens to be -- barely visible for a
    near-2:1 view like PlateCarree's default extent, but glaring for a
    projection with a fixed true aspect ratio (e.g. Orthographic's circular
    globe rendering as an ellipse). Called once, when an extent is first chosen
    (a fresh dataset/projection, or falling back from no current extent); zoom
    and pan already preserve whatever aspect ratio they started from since both
    scale x and y by the same factor/viewport.
    """
    data_width = x_range[1] - x_range[0]
    data_height = y_range[1] - y_range[0]
    if data_width <= 0 or data_height <= 0 or viewport_width <= 0 or viewport_height <= 0:
        return x_range, y_range

    target_ratio = viewport_width / viewport_height
    current_ratio = data_width / data_height
    if current_ratio > target_ratio:
        new_height = data_width / target_ratio
        pad = (new_height - data_height) / 2
        y_range = (y_range[0] - pad, y_range[1] + pad)
    elif current_ratio < target_ratio:
        new_width = data_height * target_ratio
        pad = (new_width - data_width) / 2
        x_range = (x_range[0] - pad, x_range[1] + pad)
    return x_range, y_range


def compute_panned_extent(
    x_range: tuple[float, float],
    y_range: tuple[float, float],
    viewport_width: int,
    viewport_height: int,
    dx_px: float,
    dy_px: float,
) -> Extent:
    """New (x_range, y_range) after dragging the view by (dx_px, dy_px) screen
    pixels -- a rigid translation, same span, content follows the cursor."""
    x0, x1 = x_range
    y0, y1 = y_range
    scale_x = (x1 - x0) / viewport_width
    scale_y = (y1 - y0) / viewport_height

    shift_x = -dx_px * scale_x
    shift_y = dy_px * scale_y  # screen-down (dy>0) reveals lower data y (south)

    return (x0 + shift_x, x1 + shift_x), (y0 + shift_y, y1 + shift_y)


class PlotView(QGraphicsView):
    """Displays the current raster; cursor-centered wheel zoom and click-drag pan
    (research.md §4) re-request rasterization at the new extent rather than
    stretching the currently displayed image.
    """

    viewport_changed = Signal(tuple, tuple, int, int)  # x_range, y_range, width, height

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._scene = QGraphicsScene(self)
        self.setScene(self._scene)
        self._pixmap_item: QGraphicsPixmapItem | None = None
        self._current_extent: Extent | None = None
        self._drag_start_pos = None
        self._drag_start_extent: Extent | None = None

    def display_result(self, result: RasterResult) -> None:
        """Show a RasterResult, replacing whatever was previously displayed."""
        pixmap = QPixmap.fromImage(result.image)
        if self._pixmap_item is None:
            self._pixmap_item = self._scene.addPixmap(pixmap)
        else:
            self._pixmap_item.setPixmap(pixmap)
        self._scene.setSceneRect(0, 0, pixmap.width(), pixmap.height())
        self.fitInView(self._scene.sceneRect())
        self._current_extent = (result.x_range, result.y_range)

    @property
    def current_extent(self) -> Extent | None:
        return self._current_extent

    # -- Mouse interaction (User Story 3) ------------------------------------

    def wheelEvent(self, event: QWheelEvent) -> None:
        if self._current_extent is None:
            return
        delta = event.angleDelta().y()
        if delta == 0:
            return
        factor = _ZOOM_IN_FACTOR if delta > 0 else _ZOOM_OUT_FACTOR

        viewport_size = self.viewport().size()
        cursor = event.position()
        x_range, y_range = self._current_extent
        new_extent = compute_zoomed_extent(
            x_range,
            y_range,
            viewport_size.width(),
            viewport_size.height(),
            cursor.x(),
            cursor.y(),
            factor,
        )
        self._emit_viewport_changed(new_extent)

    def mousePressEvent(self, event) -> None:
        if self._current_extent is not None:
            self._drag_start_pos = event.position()
            self._drag_start_extent = self._current_extent
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:
        if self._drag_start_pos is not None and self._drag_start_extent is not None:
            viewport_size = self.viewport().size()
            dx = event.position().x() - self._drag_start_pos.x()
            dy = event.position().y() - self._drag_start_pos.y()
            x_range, y_range = self._drag_start_extent
            new_extent = compute_panned_extent(
                x_range, y_range, viewport_size.width(), viewport_size.height(), dx, dy
            )
            self._emit_viewport_changed(new_extent)
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event) -> None:
        self._drag_start_pos = None
        self._drag_start_extent = None
        super().mouseReleaseEvent(event)

    def _emit_viewport_changed(self, extent: Extent) -> None:
        x_range, y_range = extent
        viewport_size = self.viewport().size()
        self.viewport_changed.emit(
            x_range, y_range, max(viewport_size.width(), 1), max(viewport_size.height(), 1)
        )
