# Bug Assessment: Colormap range changes with zoom, pan and time step

- **Slug**: fixed-colormap-range
- **Created**: 2026-12-30
- **Source**: pasted text
- **Verdict**: valid
- **Severity**: medium

## Report (verbatim or summarized)

> The extents of the colormap are recalculated during zooming and panning. They should not
> change with zoom, pan, or a change of time step

## Symptom

Every redraw stretches the colormap over the minimum and maximum of the values in the current
view, and the colorbar shows that same range. So the same data value gets a different color
after a zoom, a pan or a time-step change. The expected behavior is a range that stays fixed
for a variable across zoom, pan and time steps, so colors can be compared between views and
between times.

## Reproduction

1. Open a dataset with a variable that has several time steps (for example
   `uxview grid.nc data.nc`).
2. Note the colorbar's labels.
3. Zoom into a small region. The colorbar's minimum and maximum change to that region's range,
   and the plot's colors are re-stretched.
4. Pan, or change the time step. The range changes again.

The existing test `test_colorbar_updates_when_zoom_changes_the_visible_value_range`
(`tests/integration/test_main_window.py:294`) asserts step 3. Zooming onto one cell makes the
colorbar's minimum equal its maximum.

## Suspected Code Paths

- `src/uxview/render/raster.py:79-85` (`aggregate_and_shade`) is the root cause.
  - `value_range` is computed as `nanmin`/`nanmax` of the **aggregate for the current view**.
  - `tf.shade(aggregate, ..., how="linear")` is called without `span=`, so datashader also
    normalizes colors to that same per-view minimum and maximum.
  - Both run on every redraw: open, variable, time step, colormap, projection, and each
    pan/zoom on the background thread.
- `src/uxview/main_window.py:238-245` (`_display_result`) passes `result.value_range`, the
  per-view range, to `render_colorbar`, so the colorbar follows the same range.
- `src/uxview/data/models.py:13` defines `Variable.value_range`, which is never set or read
  anywhere. It looks like a slot meant for a fixed per-variable range.
- `README.md:26` documents the current behavior on purpose: "Annotated colorbar reflecting the
  currently visible data range". This report asks for that design to change.

## Root Cause Hypothesis

**Confidence: high.**

The color scale is derived from each rendered image's own aggregate, not from the variable's
data. datashader's `shade()` with no `span` stretches over the aggregate's minimum and maximum,
and the colorbar is labelled with the same numbers. Any change to which cells are visible
(zoom, pan), or to their values (time step), therefore changes the mapping.

The 001 spec has no requirement for this per-view behavior. It was an implementation choice,
written into the README and locked in by one test. It isn't a coding slip.

## Proposed Remediation

**Decided (2026-12-30): a fixed range per variable, taken from the first time step shown, plus
a "Recalculate range" action.**

1. **Initial range.** When a variable is first displayed, compute its range once as
   `nanmin` / `nanmax` over **all cells of the time step being shown**. This uses the raw
   values, not the per-view aggregate, so it doesn't depend on zoom or pan. Cache it per
   variable for the open dataset.
2. **Keep it.** Zoom, pan, time-step, colormap and projection changes all reuse the cached
   range. Switching to another variable uses that variable's range, computing it from the time
   step shown at that moment if it isn't cached yet. Switching back to an earlier variable
   reuses its cached range. Opening a dataset clears the cache.
3. **Recalculate range.** A new control next to the colorbar recomputes the current
   variable's range from all cells of the **currently displayed time step**, replaces the
   cached range, and redraws. Nothing recalculates automatically.
4. **Use it everywhere.** Pass the range to datashader as the color span,
   `tf.shade(aggregate, cmap=..., how="linear", span=(vmin, vmax))`, and return it as
   `RasterResult.value_range`, so the colorbar shows it. This applies to main-thread renders
   and background pan/zoom alike.

Values from other time steps can fall outside the range. datashader clamps them to the
colormap's end colors, which is the expected behavior for a fixed scale. The colorbar should
make the clamping visible, for example with extend arrows (matplotlib's `extend="both"`).

**Alternatives considered:**
- **Range from all time steps** (stable for the whole session). Rejected by the reporter in
  favor of the first time step plus a recalculate action. It would also have needed a full
  scan of the data.
- **Researcher-set range** (min/max fields). Deferred by the reporter to a later change.
- **Range over the cells drawn only** (leaving out the antimeridian and hidden cells). This
  matches the image more closely, but the range would then change with projection. Using all
  cells is simpler and stable.

**Files likely to change:**
- `src/uxview/render/raster.py`: `aggregate_and_shade` takes a `value_range` (span) and uses
  it for shading and the result. `rasterize()` and `RasterRequest` carry it.
- `src/uxview/render/models.py`: `ZoomRasterRequest` (and `RasterRequest`) gain a
  `value_range` field, so background pan/zoom shades with the same span.
- `src/uxview/data/dataset.py`, or a small helper: computes the range of one (variable,
  time step) slice over all cells.
- `src/uxview/main_window.py`: keeps a per-variable range cache (cleared on dataset open),
  passes the current variable's range on every render and pan/zoom request, and handles the
  "Recalculate range" action.
- `src/uxview/widgets/colorbar_view.py`, or a small new widget: the "Recalculate range"
  button, placed next to the colorbar.
- `src/uxview/render/colorbar.py`: optionally, extend arrows to show values clamped outside
  the range.
- `README.md:26`: update the colorbar description.
- `tests/integration/test_main_window.py`: replace
  `test_colorbar_updates_when_zoom_changes_the_visible_value_range`, which asserts the old
  behavior.

**Tests to add or update:**
- Unit: `aggregate_and_shade` with a fixed span returns that span as `value_range`, and the
  same pixel value gets the same color at two different extents.
- Unit: the range of a (variable, time step) slice equals `nanmin`/`nanmax` over all of that
  slice's cells, whatever the view, and NaN values are ignored.
- Integration: after open, the colorbar range stays the same after a zoom, a pan and a
  time-step change (using a dataset whose later time steps have a wider range than the
  first). Changing colormap or projection doesn't change it.
- Integration: changing the variable shows that variable's range. Switching back to the first
  variable shows its original cached range again.
- Integration: after changing the time step, "Recalculate range" sets the range to that time
  step's min/max and redraws. Opening another dataset starts with a fresh range.
- Unit or integration: the "Recalculate range" button is reachable from the keyboard
  (constitution: UX Consistency).
- Remove or invert the old zoom-colorbar test (the bug-fix rule: a test that fails before the
  fix and passes after).

## Risks & Considerations

- **Cost.** Only one time step is scanned, which is the slice already read to draw it, so the
  added cost is one `nanmin`/`nanmax` over about 1M values (milliseconds). It still touches
  the rendering pipeline, so the constitution's Performance gate asks for before/after
  numbers.
- **Clamping.** Later time steps with values outside the first step's range are drawn in the
  colormap's end colors. That's intended (it's the point of a fixed scale), but it should be
  visible on the colorbar (extend arrows) so it isn't mistaken for the true range.
- **Outliers.** One extreme value (or an unmasked fill value such as `9.96921e36` without a
  `_FillValue` attribute) would squash the useful colors into a narrow band. Per-view
  stretching partly hid this before; a fixed full range makes it visible.
- **Constant variables.** If the minimum equals the maximum, datashader's linear shading has
  zero span. The view renders blank, as it already does whenever a view is constant (a known
  existing issue). A fixed range makes a whole constant variable blank at every zoom level.
  Consider widening a zero span slightly.
- **Overlap with PR #1 (point rendering).** PR #1 changes `aggregate_and_shade`'s signature
  and `ZoomRasterRequest`. This fix touches the same functions, so it should be built on top
  of PR #1 (or rebased after it merges) to avoid conflicts. Point mode should use the same
  fixed range.
- **Behavior change.** This reverses documented behavior (README) and changes what users see.
  Worth a line in the release notes.

## Decisions

Answered by the reporter on 2026-12-30:

- **Where the range comes from:** the first time step shown, not all time steps in the data.
- **Recalculating:** add an option that recalculates the range from the currently displayed
  time step.
- **Typing in a min and max:** deferred to a later change.

## Open Questions

- [NEEDS CLARIFICATION, low impact; default assumed: "Recalculate range" uses **all cells**
  of the current time step, not only the cells in the current zoomed view. This keeps
  "Recalculate" consistent with how the initial range is computed. A "fit to view" variant
  could be added later.]
- [NEEDS CLARIFICATION, low impact; default assumed: each variable keeps its own range until
  it is recalculated or a dataset is opened. Switching variables does not reset ranges.]
