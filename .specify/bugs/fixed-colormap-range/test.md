# Bug Verification: Colormap range recalculated on zoom, pan and time-step change

- **Slug**: fixed-colormap-range
- **Tested**: 2026-12-30
- **Assessment**: ./assessment.md
- **Fix**: ./fix.md
- **Result**: verified

## Summary

The assessment's reproduction was run end to end on the real `MainWindow`
(offscreen), against both the pre-fix commit and the fixed working tree.

- **Before the fix:** the colorbar range and the color of a fixed data cell changed on zoom, pan and time-step change.
- **After the fix:** both stay constant, and Recalculate range rescales to the time step on screen.

No regressions were found. The two remaining mypy errors predate the fix (see Residual Risks).

## Checks Performed

| Check | Command / Action | Result | Notes |
|-------|------------------|--------|-------|
| Reproduction (pre-fix, control) | scratch script on a git worktree of `19548ad` | fail, as expected | the bug reproduces: the range and the probe cell's color change on zoom, pan and time step |
| Reproduction (post-fix) | same script on the working tree | pass | the range and the probe color are unchanged across steps 1–4 |
| Recalculate range (post-fix) | same script, button `click()` at time step 2 | pass | the range becomes time step 2's min/max |
| New / updated tests | `pytest tests/unit/test_value_range.py tests/unit/test_colorbar.py tests/integration/test_main_window.py -k "range or colorbar"` | pass | 20 passed |
| Regression suite | `python -m pytest -q` | pass | 116 passed, 4 slow deselected |
| Performance benchmarks | `python -m pytest -q -m slow` | pass | 4 passed |
| Lint | `ruff check .` | pass | all checks passed |
| Type-check | `mypy --python-version 3.12 src` | fail (pre-existing) | 2 errors in `data/dataset.py`, both present before the fix and fixed by PR #2; nothing from the files this fix changed |
| Manual visual pass by a person | running app | not-run | the constitution requires it; see Residual Risks |

The reproduction script is [`repro.py`](./repro.py). To run it:
`python .specify/bugs/fixed-colormap-range/repro.py "$PWD/src" <empty output dir>`

- **Dataset:** a 2° global grid (16,200 cells). `temperature` is `30·cos(lat) + 10·t` over 3 time steps, so each step has a different range.
- **Steps:** it follows the assessment's steps:
  - open the grid and data files;
  - zoom to 5–17°E, 35–47°N;
  - pan to 8–20°E, 38–50°N;
  - select time step 2.
- **What it records:** the range passed to the colorbar, and the RGB color of the cell at 11°E, 41°N in the displayed image.
- **Fixed run only:** it then presses Recalculate range.

## Output Excerpts

Before the fix (`19548ad`):

```
1-2 open:        colorbar (0.524, 29.995) probe colour (94, 201, 97)
3   zoom:        colorbar (20.46, 24.575) probe colour (30, 151, 138)
4a  pan:         colorbar (19.147, 23.744) probe colour (98, 202, 95)
4b  time step 2: colorbar (39.147, 43.744)
```

After the fix (working tree):

```
1-2 open:        colorbar (0.524, 29.995) probe colour (94, 201, 97)
3   zoom:        colorbar (0.524, 29.995) probe colour (94, 201, 97)
4a  pan:         colorbar (0.524, 29.995) probe colour (94, 201, 97)
4b  time step 2: colorbar (0.524, 29.995)
    recalculate: colorbar (20.524, 49.995)
```

Test runs:

```
20 passed, 24 deselected                (new / updated tests)
116 passed, 4 deselected                (full suite)
4 passed, 116 deselected                (slow benchmarks)
All checks passed!                      (ruff)
Found 2 errors in 1 file                (mypy: dataset.py:59, dataset.py:117, both pre-existing)
```

## Residual Risks

- **No person has looked at the running app yet.** Behavior was checked through the real window offscreen. Nobody has yet seen:
  - the button's placement;
  - the colorbar's extend arrows;
  - the look of clamped colors.

  The constitution requires this manual pass before merge.
- **mypy is not clean on this branch.** The branch is based on `002-point-render-mode`, which lacks PR #2's fix. Re-run mypy with the project config after rebasing onto `main` once PR #1 and PR #2 merge.
- **The polygon golden image (SC-004) is now narrower.** It now checks only the no-fixed-range path. The app's polygon colors intentionally differ from it.
- **Hidden cells can widen the range.** The range covers all cells, including antimeridian cells that neither render mode draws, so it can be slightly wider than the drawn data.
- **Long runs drift out of range.** A range fixed from the first time step can clip much of a strongly trending series in later steps. That is the intended behavior; the end arrows flag it, and Recalculate range resolves it.

## Recommendation

The bug fix is verified: the symptom reproduced on the pre-fix code and does not
reproduce with the fix, and all tests pass. Before merging, a person should do the
manual pass in the running app, and mypy should be confirmed clean after rebasing onto
`main` with PR #2.

## Re-verification after rebase (2026-12-30)

PR #1 and PR #2 merged into `main`. The branch was fast-forwarded to `origin/main`
(`e0a9bc1`) and the fix reapplied. There was one conflict in `src/uxview/data/dataset.py`:
two additions at the same spot, so both were kept.

| Check | Command | Result |
|-------|---------|--------|
| Type-check | `mypy src` (project config, Python 3.12) | pass: no issues in 22 source files |
| Lint | `ruff check .` | pass |
| Regression suite | `python -m pytest -q` | pass: 118 passed (116 + PR #2's 2) |
| Performance benchmarks | `python -m pytest -q -m slow` | pass: 4 passed |
| Reproduction (post-fix) | `repro.py` on the working tree | pass: output identical to the run above |

The mypy residual risk is resolved. The manual pass in the running app is still open.

## Manual verification (2026-12-30)

After the merge, the fix was tested by hand in the running app and **passed**. This closes
the last residual risk above (no person had yet looked at the running app). Per-step
notes were not recorded.
