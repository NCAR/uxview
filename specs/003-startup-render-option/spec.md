# Feature Specification: Choose the Render Mode at Startup

**Feature Branch**: `003-startup-render-option` (not yet created)

**Created**: 2026-12-31

**Status**: Draft

**Input**: User description: "Add a command line option that allows the user to choose the renderer (points or polygons) at start up. This option is helpful because for low resolution data the points method produces too many artifacts. But for high resolution data the polygon primitive is too slow."

## Overview

The viewer can draw cells two ways, chosen in the **Render** selector:

- **Polygons**: fills each cell. It is the default, and it is accurate on coarse grids, but slow on very large grids.
- **Points**: one dot per cell center. It is fast on large grids, but leaves gaps and speckle on coarse grids viewed up close.

Today the viewer always starts in Polygons. Someone opening a very large dataset from the command line waits for the slow polygon drawing to finish before they can switch to Points. This feature lets the user pick the render mode when launching the viewer, so the first plot is drawn the way they want, with no detour through the other mode.

## Clarifications

### Session 2026-12-31

- Q: Should the startup option also offer an "automatic" choice, where the viewer picks Points or Polygons based on how many cells the dataset has? → A: No. The option accepts only points or polygons; without it the viewer starts in Polygons.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Start a large dataset directly in Points (Priority: P1)

A researcher with a high-resolution dataset (millions of cells) launches the viewer from the command line, asking for Points and naming the dataset files. The viewer opens and draws the first plot as points. Polygon drawing is never attempted, so the researcher doesn't sit through the slow step.

**Why this priority**: This is the main reason for the feature. Startup on large data is where the wrong default costs the most time.

**Independent Test**: Launch with the Points option and a dataset of at least 1M cells. Confirm the first plot appears as points, the Render selector shows Points, and the time to the first plot matches a points render rather than a polygon render.

**Acceptance Scenarios**:

1. **Given** a dataset of at least 1M cells, **When** the user launches the viewer with the Points option and the dataset's files, **Then** the first plot is drawn as points, the Render selector shows **Points**, and the status bar shows `Render: Points`.
2. **Given** the viewer was launched with the Points option, **When** the first plot appears, **Then** no polygon drawing was done for it.
3. **Given** the viewer was launched with the Points option, **When** the user changes the Render selector to **Polygons**, **Then** the plot redraws as polygons, exactly as it does today.

---

### User Story 2 - Start explicitly in Polygons (Priority: P2)

A researcher with a coarse grid launches the viewer asking for Polygons, so the plot is drawn without point-mode gaps. This matches today's default. Being able to name it lets scripts and shell aliases state the mode they rely on, whatever the default is.

**Why this priority**: Same outcome as the default today, but it completes the option and keeps launches explicit and repeatable.

**Independent Test**: Launch with the Polygons option and a coarse dataset. Confirm the first plot is drawn as polygons and the selector shows Polygons.

**Acceptance Scenarios**:

1. **Given** a coarse dataset, **When** the user launches with the Polygons option, **Then** the first plot is drawn as polygons and the Render selector shows **Polygons**.
2. **Given** no render option is given, **When** the user launches the viewer, **Then** it starts in Polygons, as it does today.

---

### User Story 3 - Choose the mode before opening a file (Priority: P3)

A researcher launches the viewer with the Points option but no files, then opens a dataset from the **File** menu. The dataset is drawn in Points.

**Why this priority**: A less common path. It follows from the option setting the starting mode, not from files being given.

**Independent Test**: Launch with the Points option and no files, open a dataset from the File menu, and confirm it draws as points.

**Acceptance Scenarios**:

1. **Given** the viewer was launched with the Points option and no files, **When** the window appears, **Then** the Render selector already shows **Points**.
2. **Given** that state, **When** the user opens a dataset from the File menu, **Then** its first plot is drawn as points.

---

### User Story 4 - Mistyped mode (Priority: P3)

A researcher mistypes the mode value. The viewer says what went wrong and which values are accepted, and does not start with a guessed mode.

**Why this priority**: Good error handling for a command-line option, but not the core value.

**Independent Test**: Launch with an unrecognized mode value and confirm the message, the non-zero exit status, and that no window opens.

**Acceptance Scenarios**:

1. **Given** an unrecognized mode value, **When** the user launches the viewer, **Then** it prints a message naming the bad value and listing the accepted values (points, polygons), exits with a non-zero status, and opens no window.
2. **Given** the user asks for the viewer's help text, **When** it is shown, **Then** it lists the render option, its accepted values, and its default.

---

### Edge Cases

- **Mixed-case values**: `Points`, `POINTS` and `points` are all accepted.
- **Option given more than once**: the last one wins, the usual convention for command-line options.
- **Option without a value**: treated as an error, like an unrecognized value (User Story 4).
- **Dataset fails to open**: the existing error message is shown and the chosen mode is still selected for the next dataset opened.
- **Option position**: the option works before or after the file names.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The viewer MUST accept a command-line option that sets the starting render mode. Its only accepted values are points and polygons; there is no automatic value.
- **FR-002**: When the option is given with files, the first plot MUST be drawn in the chosen mode, without first drawing in the other mode.
- **FR-003**: When the option is given without files, the Render selector MUST show the chosen mode when the window appears, and the first dataset opened from the File menu MUST be drawn in that mode.
- **FR-004**: When the option is not given, the viewer MUST start in Polygons, unchanged from today.
- **FR-005**: The Render selector and status bar MUST show the chosen mode from the first plot on.
- **FR-006**: The option MUST only set the starting mode. The user MUST still be able to switch modes in the window, with the same behavior as today.
- **FR-007**: Mode values MUST be accepted in any letter case.
- **FR-008**: An unrecognized or missing mode value MUST produce a message that names the problem and lists the accepted values, followed by a non-zero exit, before any window opens.
- **FR-009**: The viewer's help text and the README's usage section MUST describe the option, its values and its default, and say when each mode suits: Points for very large grids, Polygons for coarse grids.
- **FR-010**: Existing ways of launching the viewer (no arguments, one combined file, a grid file followed by data files) MUST behave as they do today when the option is not given.

### Key Entities

- **Render mode**: how cells are drawn, **Polygons** or **Points**. It already exists in the viewer; this feature only lets the user choose its starting value at launch.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: On a dataset of at least 1M cells, the first plot appears at least 2× sooner when launching in Points than when launching in Polygons. This is the same speed-up the Points mode already gives on its own (feature 002).
- **SC-002**: Launching in Points never draws a polygon plot first: 100% of launches with the Points option show points as the first plot.
- **SC-003**: Every launch command that worked before this feature gives the same first plot and mode as before (no regressions).
- **SC-004**: An unrecognized mode value is reported, with the accepted values, within 1 second and without a window opening.

## Assumptions

- The option name follows the window's label: `--render points` / `--render polygons`. The exact spelling, and whether there is a short form, is a planning detail.
- The chosen mode is not remembered between launches. Saved preferences are out of scope.
- Picking the mode automatically from the grid size is out of scope (confirmed in Clarifications). The user, who knows their data, makes the choice. An automatic value could be added later as a third value without changing this feature's behavior.
- No new render modes are added. The option only offers the two that exist.
- The viewer's existing command-line behavior, file handling and Render selector (feature 002) are reused unchanged.
