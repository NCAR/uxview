# Bug Fix: Colormap range recalculated on zoom, pan and time-step change

- **Slug**: fixed-colormap-range
- **Fixed**: 2026-12-30
- **Assessment**: ./assessment.md
- **Status**: applied

## Summary

The color scale used to stretch to whatever was in view, so zooming, panning
or changing the time step recolored the data and relabeled the colorbar. Each
variable now gets a fixed range from the min and max of all its cells at the
time step shown when it is first displayed. That range is passed to datashader
as `span` for every render, both main-thread and background pan/zoom. A
**Recalculate range** button below the colorbar rescales to the time step on
screen. Opening a dataset clears the ranges.

## Changes

| File | Change | Notes |
|------|--------|-------|
| `src/uxview/data/dataset.py` | modified | new `slice_value_range(dataset, variable, time_step)`: nanmin/nanmax over all cells, (nan, nan) if all missing |
| `src/uxview/render/raster.py` | modified | `aggregate_and_shade(..., value_range=None)`; a finite range shades with `span=` (a constant range is widened ±0.5) and is returned as `RasterResult.value_range`; computes `extend`; `rasterize` and `_RasterJob` pass the request's range through |
| `src/uxview/render/models.py` | modified | `value_range: tuple \| None = None` on `RasterRequest` and `ZoomRasterRequest`; `RasterResult.extend`; `ColorbarExtend` literal type |
| `src/uxview/render/colorbar.py` | modified | `render_colorbar(..., extend="neither")` draws arrows at clamped ends |
| `src/uxview/main_window.py` | modified | `_value_ranges` cache per variable name, cleared on open; `_current_value_range()`; passes the range on every render and pan/zoom request; the "Recalculate range" `QPushButton` under the colorbar (disabled until a dataset is open) |
| `README.md` | modified | the colorbar feature line now describes the fixed range and the button |
| `tests/unit/test_value_range.py` | added test | slice range and fixed-span shading |
| `tests/unit/test_colorbar.py` | added test | extend arrows |
| `tests/integration/test_main_window.py` | replaced + added tests | the old "colorbar changes on zoom" test is replaced; range behavior through the UI |

## Diff Highlights

```python
# render/raster.py: aggregate_and_shade
if value_range is not None and math.isfinite(value_range[0]) and math.isfinite(value_range[1]):
    vmin, vmax = value_range
    span = (vmin - 0.5, vmax + 0.5) if vmin == vmax else (vmin, vmax)
    shaded = tf.shade(aggregate, cmap=cmap, how="linear", span=span)
    ...  # extend = "min" / "max" / "both" when visible values fall outside
else:
    ...  # unchanged per-view stretch
```

```python
# main_window.py
def _current_value_range(self):
    name = self._current_variable.name
    if name not in self._value_ranges:
        self._value_ranges[name] = slice_value_range(
            self._dataset, self._current_variable, self._current_time_step)
    return self._value_ranges[name]
```

## Tests Added or Updated

Unit tests in `tests/unit/test_value_range.py`:

- `test_slice_range_covers_all_cells_of_the_selected_time_step`: the range comes from one time step, over all cells.
- `test_slice_range_ignores_missing_values`: NaN cells are skipped.
- `test_slice_range_of_all_missing_data_is_nan`: an all-NaN slice gives `(nan, nan)`.
- `test_fixed_range_is_reported_and_colors_do_not_depend_on_the_view`: the same value gets the same color at two extents, and the range reported is the fixed one.
- `test_values_outside_the_fixed_range_are_clamped_and_flagged`: values past the range are drawn in the end color, and `extend == "max"`.
- `test_no_clamping_flag_when_values_fit_the_range`: `extend == "neither"` when nothing is clamped.
- `test_constant_fixed_range_still_draws_the_data`: a vmin == vmax range does not render blank.

Unit test in `tests/unit/test_colorbar.py`:

- `test_colorbar_extend_arrows_change_the_image`: the extend arrows are drawn.

Integration tests in `tests/integration/test_main_window.py`:

- `test_colorbar_range_stays_fixed_when_zooming_into_one_cell`: replaces `test_colorbar_updates_when_zoom_changes_the_visible_value_range`, which asserted the bug.
- `test_colorbar_range_stays_fixed_across_pan_time_step_colormap_and_projection`: also covers switching to points.
- `test_each_variable_keeps_its_own_range`: the first display picks the range from the current time step, and switching back restores the cached range.
- `test_recalculate_range_uses_the_displayed_time_step`: the new range sticks through a later zoom, and the view is kept.
- `test_recalculate_range_button_is_keyboard_reachable_and_needs_a_dataset`: Tab focus works, Space activates the button, and it is disabled before any dataset is open.
- `test_opening_a_dataset_resets_the_ranges`.

Before the fix, all six integration tests failed: the first three on the
changing range, the last three on the missing button. The unit module failed
to import (`slice_value_range` did not exist).

## Local Verification

- `python -m pytest -q`: 116 passed (103 before; 4 slow tests are deselected by default).
- `python -m pytest -q -m slow`: 4 passed. Switch to points took 0.509 s; variable change took 1.639 s for polygons and 0.185 s for points; re-aggregate took 0.457 s for polygons and 0.015 s for points; switching back to polygons took 2.324 s against a 3.588 s baseline. These are in line with PR #1.
- Overhead of the fix on 1,036,800 cells:
  - `slice_value_range` took 1.4 ms.
  - Point shading at 800×400 took a median of 10.9 ms without a range and 8.6 ms with a fixed span (no regression).
- `ruff check .`: all checks passed.
- `mypy --python-version 3.12 src`: 2 errors, both in `data/dataset.py` (`open_dataset` with a list of paths, and `set[Hashable]`). Both predate this fix and are fixed by PR #2 (`fix-mypy-and-multi-file-open`). This branch is based on `002-point-render-mode`, which doesn't have that fix. The one new error (colorbar `extend` typed as `str`) was fixed with the `ColorbarExtend` literal.
- `ruff format --check`: 6 files would be reformatted. All 6 were already unformatted before this change; the one new test file is formatted.
- Manual checks: **not done yet.** The constitution requires a manual pass in the running application:
  - zoom and pan, and confirm the colors and colorbar don't change;
  - step through time and watch the arrows appear where values exceed the range;
  - press Recalculate range.

## Deviations from Assessment

- **Fixed range is optional in the API.** `value_range` defaults to `None` on `aggregate_and_shade`, `RasterRequest` and `ZoomRasterRequest`. `None` keeps the old stretch-to-view shading. The app always passes a range. Keeping the default leaves the SC-004 polygon golden-image test and the point-mode unit tests valid as checks of the unchanged aggregation path. The app's own polygon colors do change, intentionally, because they now follow the fixed range. So the golden image no longer describes what the app draws, only the no-range path.
- **`RasterResult.extend` and the `ColorbarExtend` type were added.** The assessment suggested extend arrows but didn't name where the clamp information would come from. It is computed from the aggregate, so it reflects the values in view.
- **Range helper location.** `slice_value_range` went in `data/dataset.py`, one of the two places the assessment offered.
- **Button placement.** The button sits in a new `QVBoxLayout` column under the colorbar, built in `main_window.py`. `widgets/colorbar_view.py` was not changed.
- **Points mode.** The range is computed over all cells, including antimeridian cells that neither render mode draws. This follows the assessment's "all cells of the time step". Those cells can push the range slightly wider than what is drawn.

## Follow-ups

- Manual check in the running app (see above).
- Rebase onto `main` after PR #1 and PR #2 merge, then re-run mypy with the project config.
- Letting the user type in their own min and max was deferred by the user's decision.
- Consider regenerating or renaming the SC-004 golden image so its scope (the no-range path) is explicit.
- Next: `/speckit-bug-test slug=fixed-colormap-range`.

## Update after rebase (2026-12-30)

The branch was rebased onto `main` after PR #1 and PR #2 merged. `mypy src` with the
project config now reports no issues, so the two pre-existing errors noted under
Local Verification are gone. See `test.md` for the re-run.
