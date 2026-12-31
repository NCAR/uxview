from __future__ import annotations

from pathlib import Path
from typing import Any

from PySide6.QtGui import QAction
from PySide6.QtWidgets import (
    QFileDialog,
    QHBoxLayout,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QStatusBar,
    QVBoxLayout,
    QWidget,
)

from uxview.data.dataset import Dataset, DatasetLoadError, open_dataset, slice_value_range
from uxview.data.models import TimeStep, Variable
from uxview.render.colorbar import render_colorbar
from uxview.render.models import (
    DEFAULT_RENDER_MODE,
    RasterResult,
    RenderMode,
    ZoomRasterRequest,
)
from uxview.render.outlines import ProjectedOutlines, project_outlines
from uxview.render.points import CellCenters, build_cell_centers, build_point_frame
from uxview.render.projection import DEFAULT_PROJECTION
from uxview.render.raster import (
    RasterEngine,
    aggregate_and_shade,
    build_geodataframe,
    full_extent,
)
from uxview.widgets.colorbar_view import ColorbarView
from uxview.widgets.colormap_selector import DEFAULT_COLORMAP, ColormapSelector
from uxview.widgets.plot_view import PlotView, fit_aspect_ratio
from uxview.widgets.projection_selector import ProjectionSelector
from uxview.widgets.render_mode_selector import RenderModeSelector
from uxview.widgets.timestep_selector import TimeStepSelector
from uxview.widgets.variable_selector import VariableSelector


class MainWindow(QMainWindow):
    """Top-level window; wires together dataset loading, selectors, and the plot view."""

    def __init__(self, render_mode: RenderMode = DEFAULT_RENDER_MODE) -> None:
        """`render_mode` is the mode the window starts in, e.g. from the `--render`
        command-line option; the first dataset opened is drawn in it."""
        super().__init__()
        self.setWindowTitle("UXarray Viewer")
        self.resize(1000, 700)

        self._dataset: Dataset | None = None
        self._current_variable: Variable | None = None
        self._current_time_step: TimeStep | None = None
        self._current_colormap: str = DEFAULT_COLORMAP
        self._current_projection: str = DEFAULT_PROJECTION
        self._current_render_mode: RenderMode = render_mode
        # Built on the main thread whenever dataset/variable/time-step/projection/
        # render mode changes, then reused across pan/zoom (see render/raster.py:
        # building either frame touches cartopy/PROJ, which is not safe off the
        # main thread). Polygon geodataframe in POLYGONS mode, point frame in POINTS.
        self._current_frame: Any | None = None
        # Projected cell centers for point mode, cached per (dataset, projection) so
        # variable/time-step/colormap changes only re-slice values (research.md §4).
        self._current_cell_centers: CellCenters | None = None
        # The fixed color-scale range per variable name: taken from all cells of
        # the time step shown when the variable is first displayed, then kept
        # through pan, zoom, time-step, colormap, projection and render-mode
        # changes until "Recalculate range" or a new dataset replaces it.
        self._value_ranges: dict[str, tuple[float, float]] = {}
        # Continent outlines projected into the current projection, built on the
        # main thread (cartopy/PROJ) the first time they are drawn in it.
        self._projected_outlines: ProjectedOutlines | None = None

        self._open_combined_action = QAction("Open Combined Dataset...", self)
        self._open_combined_action.triggered.connect(self._prompt_open_combined)
        self._open_grid_and_data_action = QAction("Open Grid + Data Files...", self)
        self._open_grid_and_data_action.triggered.connect(self._prompt_open_grid_and_data)
        file_menu = self.menuBar().addMenu("&File")
        file_menu.addAction(self._open_combined_action)
        file_menu.addAction(self._open_grid_and_data_action)

        # On at every start and never saved (FR-003); its checked state is the
        # only record of whether outlines are shown.
        self._outlines_action = QAction("&Continental Boundaries", self)
        self._outlines_action.setCheckable(True)
        self._outlines_action.setChecked(True)
        self._outlines_action.toggled.connect(self._on_outlines_toggled)
        self._overlays_menu = self.menuBar().addMenu("&Overlays")
        self._overlays_menu.addAction(self._outlines_action)

        central = QWidget(self)
        layout = QVBoxLayout(central)

        self._controls_layout = QHBoxLayout()
        self._variable_selector = VariableSelector(central)
        self._variable_selector.selection_changed.connect(self._on_variable_changed)
        self._time_step_selector = TimeStepSelector(central)
        self._time_step_selector.selection_changed.connect(self._on_time_step_changed)
        self._colormap_selector = ColormapSelector(central)
        self._colormap_selector.selection_changed.connect(self._on_colormap_changed)
        self._projection_selector = ProjectionSelector(central)
        self._projection_selector.selection_changed.connect(self._on_projection_changed)
        self._render_mode_selector = RenderModeSelector(central, initial=render_mode)
        self._render_mode_selector.selection_changed.connect(self._on_render_mode_changed)
        self._controls_layout.addWidget(self._variable_selector)
        self._controls_layout.addWidget(self._time_step_selector)
        self._controls_layout.addWidget(self._colormap_selector)
        self._controls_layout.addWidget(self._projection_selector)
        self._controls_layout.addWidget(self._render_mode_selector)
        self._controls_layout.addStretch(1)
        layout.addLayout(self._controls_layout)

        plot_row = QHBoxLayout()
        self._plot_view = PlotView(central)
        self._plot_view.viewport_changed.connect(self._on_viewport_changed)
        plot_row.addWidget(self._plot_view, stretch=1)
        colorbar_column = QVBoxLayout()
        self._colorbar_view = ColorbarView(central)
        colorbar_column.addWidget(self._colorbar_view, stretch=1)
        self._recalculate_range_button = QPushButton("Recalculate range", central)
        self._recalculate_range_button.setToolTip(
            "Rescale the colors to the minimum and maximum of the time step shown"
        )
        self._recalculate_range_button.setEnabled(False)
        self._recalculate_range_button.clicked.connect(self._on_recalculate_range)
        colorbar_column.addWidget(self._recalculate_range_button)
        plot_row.addLayout(colorbar_column)
        layout.addLayout(plot_row, stretch=1)

        self._raster_engine = RasterEngine(self)
        self._raster_engine.result_ready.connect(self._display_result)

        self.setCentralWidget(central)
        self.setStatusBar(QStatusBar(self))
        self.statusBar().showMessage("Open a dataset to begin.")

    # -- Dataset opening (User Story 1) -----------------------------------------

    _NETCDF_FILTER = "NetCDF files (*.nc);;All files (*)"

    def _prompt_open_combined(self) -> None:
        """A single file containing both grid topology and data (research.md §3)."""
        path, _ = QFileDialog.getOpenFileName(
            self, "Open Combined Grid+Data File", "", self._NETCDF_FILTER
        )
        if not path:
            return
        self.open_paths([Path(path)])

    def _prompt_open_grid_and_data(self) -> None:
        """A grid-topology file plus one or more separate data files (research.md
        §3) -- two explicit dialogs rather than one multi-select dialog, so which
        file is the grid is never ambiguous or dependent on click order."""
        grid_path, _ = QFileDialog.getOpenFileName(
            self, "Select Grid File", "", self._NETCDF_FILTER
        )
        if not grid_path:
            return
        data_paths, _ = QFileDialog.getOpenFileNames(
            self, "Select Data File(s)", "", self._NETCDF_FILTER
        )
        if not data_paths:
            return
        self.open_paths([Path(grid_path), *[Path(p) for p in data_paths]])

    def open_paths(self, paths: list[Path]) -> None:
        """Open the given file(s) as a dataset and display its default plot.

        On failure, shows an error message and leaves any previously displayed
        plot untouched (FR-008).
        """
        try:
            dataset = open_dataset(paths)
        except DatasetLoadError as exc:
            QMessageBox.critical(self, "Could Not Open Dataset", str(exc))
            return

        self._dataset = dataset
        self._current_cell_centers = None
        self._value_ranges.clear()
        self._recalculate_range_button.setEnabled(True)
        self._current_variable = dataset.variables[0]
        self._current_time_step = dataset.time_steps[0]
        self._variable_selector.set_variables(dataset.variables)
        self._time_step_selector.set_time_steps(dataset.time_steps)
        self._render_current_selection(extent=self._full_extent())
        self.statusBar().showMessage(self._status_text())

    # -- Variable / time-step selection (User Story 2) -----------------------

    def _on_variable_changed(self, index: int) -> None:
        assert self._dataset is not None
        self._current_variable = self._dataset.variables[index]
        self._render_current_selection(extent=self._current_extent())
        self.statusBar().showMessage(self._status_text())

    def _on_time_step_changed(self, index: int) -> None:
        assert self._dataset is not None
        self._current_time_step = self._dataset.time_steps[index]
        self._render_current_selection(extent=self._current_extent())
        self.statusBar().showMessage(self._status_text())

    def _on_colormap_changed(self, colormap: str) -> None:
        self._current_colormap = colormap
        if self._dataset is not None:
            self._render_current_selection(extent=self._current_extent())

    def _on_projection_changed(self, projection: str) -> None:
        self._current_projection = projection
        if self._dataset is not None:
            # A previous view's extent has no meaning in a different projection's
            # coordinate space (degrees vs. projected meters, different origins),
            # so always reset to the new projection's full extent rather than
            # trying to preserve the old zoom/pan (unlike variable/time-step
            # changes, which do preserve it per FR-007).
            self._current_cell_centers = None
            self._render_current_selection(extent=self._full_extent())

    def _on_render_mode_changed(self, mode: RenderMode) -> None:
        self._current_render_mode = mode
        if self._dataset is not None:
            # Keep the current zoom/pan (FR-006): both modes share one coordinate
            # space for a given projection.
            self._render_current_selection(extent=self._current_extent())
            self.statusBar().showMessage(self._status_text())

    def _on_recalculate_range(self) -> None:
        """Replace the current variable's fixed range with the min/max of the
        time step now shown, and redraw at the current view."""
        if self._dataset is None:
            return
        assert self._current_variable is not None
        assert self._current_time_step is not None
        self._value_ranges[self._current_variable.name] = slice_value_range(
            self._dataset, self._current_variable, self._current_time_step
        )
        self._render_current_selection(extent=self._current_extent())

    def _on_outlines_toggled(self, _checked: bool) -> None:
        """Redraw the current view with or without outlines (FR-007): the
        already-built frame is re-aggregated at the current extent in the
        background, so nothing is reloaded or re-projected."""
        extent = self._plot_view.current_extent
        if self._current_frame is None or extent is None:
            return
        viewport_size = self._plot_view.viewport().size()
        self._on_viewport_changed(
            *extent, max(viewport_size.width(), 1), max(viewport_size.height(), 1)
        )

    def _current_value_range(self) -> tuple[float, float]:
        """The current variable's fixed range, computed from the time step on
        screen the first time the variable is shown."""
        assert self._dataset is not None
        assert self._current_variable is not None
        assert self._current_time_step is not None
        name = self._current_variable.name
        if name not in self._value_ranges:
            self._value_ranges[name] = slice_value_range(
                self._dataset, self._current_variable, self._current_time_step
            )
        return self._value_ranges[name]

    def _cell_centers(self) -> CellCenters:
        """The cached point-mode cell centers, rebuilt only for a new dataset or
        projection. Main thread only (calls cartopy/PROJ)."""
        assert self._dataset is not None
        centers = self._current_cell_centers
        if centers is None or centers.projection != self._current_projection:
            centers = build_cell_centers(self._dataset, self._current_projection)
            self._current_cell_centers = centers
        return centers

    def _outline_overlay(self) -> ProjectedOutlines | None:
        """The outlines to draw, or None when Continental Boundaries is off.
        Re-projected only when the projection changed. Main thread only."""
        if not self._outlines_action.isChecked():
            return None
        outlines = self._projected_outlines
        if outlines is None or outlines.projection != self._current_projection:
            outlines = project_outlines(self._current_projection)
            self._projected_outlines = outlines
        return outlines

    def _full_extent(self) -> tuple[tuple[float, float], tuple[float, float]]:
        assert self._dataset is not None
        if self._current_render_mode is RenderMode.POINTS:
            return full_extent(
                self._dataset, self._current_projection, RenderMode.POINTS, self._cell_centers()
            )
        return full_extent(self._dataset, self._current_projection)

    def _current_extent(self) -> tuple[tuple[float, float], tuple[float, float]]:
        """The extent to render at: the view's current extent if it has one
        (preserving zoom/pan, FR-007), otherwise the dataset's full extent."""
        assert self._dataset is not None
        return self._plot_view.current_extent or self._full_extent()

    # -- Mouse zoom / pan (User Story 3) -------------------------------------

    def _on_viewport_changed(
        self,
        x_range: tuple[float, float],
        y_range: tuple[float, float],
        width: int,
        height: int,
    ) -> None:
        if self._current_frame is None or self._current_variable is None:
            return
        request = ZoomRasterRequest(
            frame=self._current_frame,
            render_mode=self._current_render_mode,
            variable_name=self._current_variable.name,
            colormap=self._current_colormap,
            x_range=x_range,
            y_range=y_range,
            plot_width=width,
            plot_height=height,
            value_range=self._current_value_range(),
            outlines=self._outline_overlay(),
        )
        self._raster_engine.submit(request)

    # -- Rendering ----------------------------------------------------------

    def _render_current_selection(
        self, extent: tuple[tuple[float, float], tuple[float, float]]
    ) -> None:
        assert self._dataset is not None
        assert self._current_variable is not None
        assert self._current_time_step is not None

        viewport_size = self._plot_view.viewport().size()
        plot_width = max(viewport_size.width(), 1)
        plot_height = max(viewport_size.height(), 1)
        x_range, y_range = fit_aspect_ratio(*extent, plot_width, plot_height)

        # Main thread only: rebuilds the frame (touches cartopy/PROJ) and caches it
        # for reuse by subsequent pan/zoom, which run on a background thread via
        # RasterEngine and must never project anything themselves.
        if self._current_render_mode is RenderMode.POINTS:
            self._current_frame = build_point_frame(
                self._dataset, self._current_variable, self._current_time_step, self._cell_centers()
            )
        else:
            self._current_frame = build_geodataframe(
                self._dataset,
                self._current_variable,
                self._current_time_step,
                self._current_projection,
            )
        result = aggregate_and_shade(
            self._current_frame,
            self._current_render_mode,
            self._current_variable.name,
            self._current_colormap,
            x_range,
            y_range,
            plot_width,
            plot_height,
            value_range=self._current_value_range(),
            outlines=self._outline_overlay(),
        )
        self._display_result(result)

    def _display_result(self, result: RasterResult) -> None:
        self._plot_view.display_result(result)
        colorbar_size = self._colorbar_view.size()
        colorbar_image = render_colorbar(
            self._current_colormap,
            result.value_range,
            colorbar_size.width(),
            max(colorbar_size.height(), 1),
            extend=result.extend,
        )
        self._colorbar_view.display_colorbar(colorbar_image)

    def _status_text(self) -> str:
        assert self._current_variable is not None
        assert self._current_time_step is not None
        return (
            f"Variable: {self._current_variable.display_name} | "
            f"Time: {self._current_time_step.label} | "
            f"Render: {self._current_render_mode.value}"
        )
