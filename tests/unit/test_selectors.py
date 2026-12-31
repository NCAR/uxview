from __future__ import annotations

from uxview.data.models import TimeStep, Variable
from uxview.render.models import DEFAULT_RENDER_MODE, RenderMode
from uxview.render.projection import COMMON_PROJECTIONS, DEFAULT_PROJECTION
from uxview.widgets.colormap_selector import (
    COMMON_COLORMAPS,
    DEFAULT_COLORMAP,
    ColormapSelector,
)
from uxview.widgets.projection_selector import ProjectionSelector
from uxview.widgets.render_mode_selector import RenderModeSelector
from uxview.widgets.timestep_selector import TimeStepSelector
from uxview.widgets.variable_selector import VariableSelector

_VARIABLES = [
    Variable(name="temperature", display_name="temperature", has_time_dimension=True),
    Variable(name="pressure", display_name="pressure", has_time_dimension=True),
]


def test_variable_selector_lists_all_variables(qtbot):
    selector = VariableSelector()
    qtbot.addWidget(selector)

    selector.set_variables(_VARIABLES)

    assert selector.current_variable() == _VARIABLES[0]
    assert selector._combo.count() == 2
    assert [selector._combo.itemText(i) for i in range(2)] == ["temperature", "pressure"]


def test_variable_selector_emits_signal_on_user_change(qtbot):
    selector = VariableSelector()
    qtbot.addWidget(selector)
    selector.set_variables(_VARIABLES)

    with qtbot.waitSignal(selector.selection_changed, timeout=1000) as blocker:
        selector._combo.setCurrentIndex(1)

    assert blocker.args == [1]
    assert selector.current_variable() == _VARIABLES[1]


def test_timestep_selector_with_multiple_steps_is_enabled(qtbot):
    selector = TimeStepSelector()
    qtbot.addWidget(selector)

    selector.set_time_steps([TimeStep(index=0, label="t0"), TimeStep(index=1, label="t1")])

    assert selector._combo.isEnabled()
    assert selector._combo.count() == 2


def test_timestep_selector_with_single_step_shows_it_but_disables_control(qtbot):
    selector = TimeStepSelector()
    qtbot.addWidget(selector)

    selector.set_time_steps([TimeStep(index=0, label="(single time step)")])

    assert selector._combo.count() == 1
    assert selector._combo.itemText(0) == "(single time step)"
    assert not selector._combo.isEnabled()
    assert selector.current_time_step() == TimeStep(index=0, label="(single time step)")


def test_colormap_selector_lists_common_colormaps_with_viridis_default(qtbot):
    selector = ColormapSelector()
    qtbot.addWidget(selector)

    assert selector.current_colormap() == DEFAULT_COLORMAP
    assert [selector._combo.itemText(i) for i in range(selector._combo.count())] == (
        COMMON_COLORMAPS
    )


def test_colormap_selector_emits_signal_on_user_change(qtbot):
    selector = ColormapSelector()
    qtbot.addWidget(selector)

    with qtbot.waitSignal(selector.selection_changed, timeout=1000) as blocker:
        selector._combo.setCurrentText("plasma")

    assert blocker.args == ["plasma"]
    assert selector.current_colormap() == "plasma"


def test_projection_selector_lists_common_projections_with_platecarree_default(qtbot):
    selector = ProjectionSelector()
    qtbot.addWidget(selector)

    assert selector.current_projection() == DEFAULT_PROJECTION
    assert [selector._combo.itemText(i) for i in range(selector._combo.count())] == (
        COMMON_PROJECTIONS
    )


def test_projection_selector_emits_signal_on_user_change(qtbot):
    selector = ProjectionSelector()
    qtbot.addWidget(selector)

    with qtbot.waitSignal(selector.selection_changed, timeout=1000) as blocker:
        selector._combo.setCurrentText("Robinson")

    assert blocker.args == ["Robinson"]
    assert selector.current_projection() == "Robinson"


def test_render_mode_selector_lists_polygons_and_points_with_polygons_default(qtbot):
    selector = RenderModeSelector()
    qtbot.addWidget(selector)

    assert selector.current_render_mode() is RenderMode.POLYGONS
    assert DEFAULT_RENDER_MODE is RenderMode.POLYGONS
    assert [selector._combo.itemText(i) for i in range(selector._combo.count())] == [
        "Polygons",
        "Points",
    ]


def test_render_mode_selector_emits_signal_on_user_change(qtbot):
    selector = RenderModeSelector()
    qtbot.addWidget(selector)

    with qtbot.waitSignal(selector.selection_changed, timeout=1000) as blocker:
        selector._combo.setCurrentText("Points")

    assert blocker.args == [RenderMode.POINTS]
    assert selector.current_render_mode() is RenderMode.POINTS


def test_render_mode_selector_can_start_on_points(qtbot):
    selector = RenderModeSelector(initial=RenderMode.POINTS)
    qtbot.addWidget(selector)

    assert selector.current_render_mode() is RenderMode.POINTS
    assert selector._combo.currentText() == "Points"


def test_render_mode_selector_started_on_points_still_emits_on_user_change(qtbot):
    selector = RenderModeSelector(initial=RenderMode.POINTS)
    qtbot.addWidget(selector)

    with qtbot.waitSignal(selector.selection_changed, timeout=1000) as blocker:
        selector._combo.setCurrentText("Polygons")

    assert blocker.args == [RenderMode.POLYGONS]
