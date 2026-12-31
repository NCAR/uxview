# Data Model: Choose the Render Mode at Startup

This feature adds no new data. It reuses one existing value and adds one input that
maps onto it.

## RenderMode (existing, `src/uxview/render/models.py`)

| Value | Display text | Meaning |
|---|---|---|
| `RenderMode.POLYGONS` | "Polygons" | fill each cell (default, `DEFAULT_RENDER_MODE`) |
| `RenderMode.POINTS` | "Points" | one pixel at each cell center |

Unchanged by this feature.

## Startup render option (new input)

| Field | Values | Default | Rules |
|---|---|---|---|
| `--render` | `points`, `polygons` | `polygons` | Any letter case is accepted. If repeated, the last one wins. It may appear before, between or after the file names. Any other value, or a missing value, is an error. |

It maps to `RenderMode` through a fixed table: `points` → `POINTS`,
`polygons` → `POLYGONS` (research.md §4).

## Lifecycle

```text
command line ──parse──▶ RenderMode ──▶ MainWindow(render_mode=…)
                                         ├─ RenderModeSelector initial value
                                         └─ _current_render_mode
                                                │
                       open_paths(files) ───────┘  first plot in that mode
                                                │
                       user changes the selector ──▶ same behavior as feature 002
```

The option sets only the starting value. Afterwards the mode belongs to the window
exactly as in feature 002: it carries across variable, time-step, colormap and
projection changes and across datasets, and lasts for the session only. It is not
saved between launches.
