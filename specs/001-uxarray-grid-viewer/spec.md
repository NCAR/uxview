# Feature Specification: UXarray Unstructured Grid Viewer

**Feature Branch**: `001-uxarray-grid-viewer`

**Created**: 2026-07-30

**Status**: Draft

**Input**: User description: "Build an application that will use UXarray to open data sets that contain unstructured grids and will plot a single variable and time step in a GUI window. The application will allow zooming in on the image with the mouse. The variable and time step will be specified by widgets in the GUI. Other options will be added later, such as the specification of a map projection, or changing the colormap, or displaying metadata as text within the GUI."

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Open a dataset and view its default plot (Priority: P1)

A researcher launches the application and opens an unstructured-grid dataset. The
application loads the dataset and immediately renders a plot of a default variable at
a default time step, so the researcher can confirm the dataset loaded correctly before
choosing what to inspect in detail.

**Why this priority**: Without a working, visible plot, no other capability in this
feature has any value. This is the minimum slice that proves the application can read
an unstructured-grid dataset and render it at all.

**Independent Test**: Can be fully tested by opening a known-good sample dataset and
confirming a plot appears in the GUI window without errors, delivering a working
end-to-end "open and see the data" experience.

**Acceptance Scenarios**:

1. **Given** the application is running with no dataset loaded, **When** the researcher
   opens a valid unstructured-grid dataset, **Then** the application displays a plot of
   a variable from that dataset in the GUI window.
2. **Given** a dataset has been loaded and plotted, **When** the researcher opens a
   different valid dataset, **Then** the application replaces the current plot with a
   plot from the newly opened dataset.
3. **Given** the researcher attempts to open a file that is not a valid unstructured-grid
   dataset, **When** the load is attempted, **Then** the application shows a clear error
   message and leaves any previously loaded plot unchanged.

---

### User Story 2 - Select which variable and time step to display (Priority: P1)

Once a dataset is loaded, the researcher uses widgets in the GUI to choose which
variable and which time step to visualize, and the plot updates to reflect that
selection.

**Why this priority**: The feature description's core purpose is inspecting a specific
variable at a specific time step. Without this control, the application only ever shows
whatever was loaded by default, which does not meet the stated need.

**Independent Test**: Can be fully tested by loading a dataset with multiple variables
and time steps, selecting a different variable and/or time step via the widgets, and
confirming the plot updates to show the newly selected data.

**Acceptance Scenarios**:

1. **Given** a dataset with multiple plottable variables is loaded, **When** the
   researcher selects a different variable from the variable widget, **Then** the plot
   updates to display the newly selected variable at the currently selected time step.
2. **Given** a dataset with multiple time steps is loaded, **When** the researcher
   selects a different time step from the time step widget, **Then** the plot updates to
   display the currently selected variable at the newly selected time step.
3. **Given** a dataset with only a single time step, **When** the researcher views the
   time step widget, **Then** the widget clearly reflects that only one time step is
   available rather than appearing broken or empty.

---

### User Story 3 - Zoom into the plot with the mouse (Priority: P2)

While viewing a plot, the researcher uses the mouse to zoom into a region of interest
to inspect fine spatial detail in the unstructured grid.

**Why this priority**: Zooming is explicitly called out as a required interaction, and
unstructured grids often contain fine-resolution regions that are unreadable at full
extent. It depends on a plot already being visible (User Story 1) but is independent of
variable/time-step selection (User Story 2).

**Independent Test**: Can be fully tested by loading any dataset, producing a plot, and
using the mouse to zoom in and out, confirming the displayed extent changes accordingly
and the underlying data is redrawn at the new extent.

**Acceptance Scenarios**:

1. **Given** a plot is displayed, **When** the researcher uses the mouse to zoom in on a
   region, **Then** the plot redraws to show that region in greater detail.
2. **Given** the researcher has zoomed into a region, **When** the researcher zooms back
   out, **Then** the plot returns toward the full extent of the data.
3. **Given** the researcher changes the selected variable or time step while zoomed in,
   **When** the plot updates, **Then** the current zoomed extent is preserved rather than
   resetting to the full view.

---

### Edge Cases

- What happens when the researcher selects a variable that is not defined on the
  dataset's unstructured grid (e.g., a scalar or non-spatial variable)?
- How does the system handle a dataset whose grid is valid but whose selected variable
  contains missing/fill values in some grid cells?
- How does the system handle an attempt to zoom in far enough that no grid cells remain
  visible, or zoom out beyond the data's full extent?
- What happens if the researcher tries to select a variable or time step before any
  dataset has been opened?
- How does the system respond if the dataset file becomes unreadable or is removed
  after it has already been loaded?

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The application MUST allow the researcher to open a dataset containing an
  unstructured grid either as a single combined file, or as a separate grid-topology
  file plus one or more associated data files, with the application auto-detecting
  which case applies.
- **FR-002**: Upon successfully opening a dataset, the application MUST display a plot
  of a default variable at a default time step without requiring further user action.
- **FR-003**: The application MUST provide a widget that lists the plottable variables
  available in the currently loaded dataset and allows the researcher to select one.
- **FR-004**: The application MUST provide a widget that lists the available time steps
  in the currently loaded dataset and allows the researcher to select one.
- **FR-005**: The application MUST update the displayed plot whenever the researcher
  selects a different variable or a different time step, showing only the newly
  selected combination.
- **FR-006**: The application MUST allow the researcher to zoom into and out of the
  displayed plot using the mouse scroll wheel (or trackpad scroll gesture), centered on
  the current cursor position.
- **FR-007**: The application MUST preserve the current zoom extent when the researcher
  changes the selected variable or time step.
- **FR-008**: The application MUST reject files that are not valid unstructured-grid
  datasets and inform the researcher with a clear error message, without discarding any
  previously loaded plot.
- **FR-009**: The application MUST be structured so that additional display options
  (map projection, colormap selection, metadata display) can be added later without
  requiring the variable/time-step selection or zoom behavior to be redesigned.
- **FR-010**: The application MUST visually indicate which variable and time step are
  currently being displayed at all times.

### Key Entities

- **Dataset**: An opened unstructured-grid data source consisting of grid topology
  (node/edge/face connectivity) and one or more associated data variables; has an
  identity (e.g., file path or name) shown to the researcher.
- **Variable**: A named, plottable quantity defined on the dataset's grid; may vary
  across time steps and grid elements.
- **Time Step**: A single point along the dataset's time dimension at which a variable
  can be evaluated and plotted; a dataset may have one or many.
- **Plot View**: The current on-screen rendering of one variable at one time step,
  including the current zoom extent.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: A researcher can open a valid unstructured-grid dataset and see a rendered
  plot within 10 seconds for typical dataset sizes.
- **SC-002**: A researcher can switch between any available variable and time step and
  see the plot reflect that change within 3 seconds, without restarting the application.
- **SC-003**: A researcher can zoom into a specific region of interest in the plot and
  perceive additional spatial detail, without needing to consult external documentation
  to discover how zooming works.
- **SC-004**: 90% of researchers familiar with visualizing gridded scientific data can,
  without training, open a dataset and display a chosen variable and time step on their
  first attempt.
- **SC-005**: Attempting to open an invalid or unsupported file never leaves the
  application in an unresponsive or crashed state.

## Assumptions

- The application is a single-user desktop GUI tool; multi-user or web-hosted access is
  out of scope for this feature.
- "Unstructured grid dataset" refers to data compatible with UXarray's supported grid
  conventions (e.g., UGRID, MPAS, ICON, SCRIP, Exodus); support for a specific
  additional convention beyond what UXarray already reads is out of scope.
- A dataset may define more than one plottable variable and more than one time step;
  the application must handle the case of exactly one of either gracefully.
- Map projection selection, colormap selection, and on-screen metadata display are
  explicitly deferred to future work per the feature description, and are out of scope
  for this specification.
- "Zooming in on the image with the mouse" refers to spatial zoom on the rendered plot
  only; it does not imply any data export, measurement, or annotation capability.
- Default variable and default time step selection (User Story 1) use the first
  available variable and first available time step in the dataset when no other
  preference is indicated.
