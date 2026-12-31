# Quickstart: Validate Continent Outlines

**Feature**: [spec.md](./spec.md) | **Contract**: [contracts/overlays.md](./contracts/overlays.md)

## Prerequisites

```bash
pip install -e ".[dev]"
ls src/uxview/resources/outlines/   # coarse.parquet  detailed.parquet  README.md
```

## 1. Automated checks

```bash
ruff check .
mypy src
pytest                 # includes the new outlines unit tests and Overlays integration tests
pytest -m slow         # local only: pan/zoom, toggle and projection-change timings at ~1M cells
```

Expected:
- ruff and mypy report zero errors;
- all tests pass. On CI the 2 golden-image comparisons are still skipped, as expected.

The slow run prints the numbers for `benchmarks.md`:
- redraw time with outlines on and off, per render mode (SC-003);
- toggle time (SC-004);
- extra time on a projection change.

## 2. Offline check (SC-005)

Turn off Wi-Fi, or run on a machine that has never run cartopy. Then:

```bash
mv ~/.local/share/cartopy ~/.local/share/cartopy.bak   # hide cartopy's download cache
uxview path/to/global.nc
mv ~/.local/share/cartopy.bak ~/.local/share/cartopy
```

Expected: the first plot shows continent outlines and country borders. There is no download,
no error and no warning about a download.

## 3. Manual pass (constitution III; record the results in `benchmarks.md`)

Use a global dataset of about 1M cells. Then add a coarse grid for the Points-mode check.

| # | Action | Expected |
|---|---|---|
| 1 | `uxview global.nc` | The first plot shows thin black coastlines and country borders over the data (US1, FR-004). |
| 2 | Look at West Africa and Brazil, and at the France–Spain border | The lines follow the coast and the border (US1 scenarios 2 and 4). |
| 3 | Open the menu bar | **File** then **Overlays**. **Overlays → Continental Boundaries** shows a check mark (FR-001 to FR-003). |
| 4 | Zoom about 10× into the Mediterranean, then pan | The outlines switch to detailed and follow the coast closely, without blocky segments. Pan and zoom stay smooth (FR-010a, SC-002, SC-003). |
| 5 | Zoom back out past 2× | The outlines switch back to coarse without a visible jump in position. |
| 6 | Switch to Points, then change the time step and the colormap | The outlines stay put and stay correct (US2 scenario 3). |
| 7 | Change the projection: Robinson, Mollweide, Mercator, Orthographic | The outlines are correct in each. There are no lines across the map at 180°. Orthographic shows only the visible side (FR-008, US2 scenario 4). |
| 8 | Alt+O, then select Continental Boundaries with the keyboard | The outlines disappear within 0.5 s, the zoom is kept and the data is unchanged (US3, FR-007, FR-011, SC-004). |
| 9 | With outlines off: pan, change the projection, open another dataset | The outlines stay hidden (US3 scenario 3). |
| 10 | Turn outlines back on | They reappear for the current view (US3 scenario 2). |
| 11 | Edge case: start `uxview` with no file, toggle off and on, then open a file | No error. The plot follows the final state of the check mark. |
| 12 | Edge case: dark colormap (e.g. `viridis` low values) | Black lines are hard to see over the darkest colors. This is accepted (spec edge case). |
