# Feature Specification: Point Rendering Mode

**Feature Branch**: `002-point-render-mode`

**Created**: 2026-12-30

**Status**: Draft

**Input**: User description: "Add an option to render the data as a point collection using datashader, while preserving the current behavior of rendering using polygons"

## Clarifications

### Session 2026-12-30

- Q: How large should each point be on screen in Points mode? → A: Fixed at 1 pixel at every zoom level, with no automatic growing and no size control.
- Q: Should point mode show the cells that cross the map's wrap-around edge (such as the date line), even though polygon mode leaves those cells out? → A: No. Point mode leaves them out, so it shows exactly the same cells as polygon mode.
- Q: On large grids, how much faster than polygon mode must point mode be? → A: At least 2× faster. On grids of 1 million cells or more, opening a variable or changing the time step in point mode takes at most half as long as in polygon mode.
- Q: When the researcher switches from points back to polygons, must the redraw also finish within 2 seconds for a grid of up to 1 million cells? → A: No. Switching to points must finish within 2 seconds. Switching back to polygons must be no slower than drawing that same view in polygon mode today.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Switch the plot to point rendering (Priority: P1)

A researcher has a dataset open and the plot is drawn the way it is today: each grid
cell is filled as a polygon. They choose a "Points" rendering option, and the plot is
redrawn with each cell shown as a single point at its center, colored by the cell's
value. Points are cheaper to draw than full cell shapes, so this gives a faster view of
very large grids. It also shows how the cells are spread across the domain.

**Why this priority**: This is the whole feature: a second way to draw the same data.
Without it nothing new is delivered.

**Independent Test**: Open a dataset, select the point option, and confirm that the plot
now shows one colored point per cell at the cell's center position, using the same
colormap and color scale legend as the polygon view.

**Acceptance Scenarios**:

1. **Given** a dataset is open and shown as polygons, **When** the researcher selects
   the point rendering option, **Then** the plot is redrawn as points, one per drawn cell,
   each colored by that cell's value under the current colormap.
2. **Given** the plot is shown as points, **When** the researcher selects the polygon
   rendering option, **Then** the plot is redrawn exactly as it would have been before
   this feature existed.
3. **Given** the plot is shown as points, **When** the researcher looks at the color
   legend, **Then** the legend reflects the range of values actually shown in the point
   view.

---

### User Story 2 - Keep the chosen mode while exploring (Priority: P1)

Having chosen a rendering mode, the researcher keeps working as usual: they change the
variable, the time step, the colormap or the projection, and they zoom and pan. The plot
stays in the chosen mode throughout and responds the same way it does in polygon mode.

**Why this priority**: A mode that resets or breaks as soon as the researcher does
anything else is not usable. This is needed for the option to be worth having.

**Independent Test**: Select point mode, then change each of variable, time step,
colormap and projection in turn, and zoom and pan. After each action, confirm that the
plot is still drawn as points and shows the right data.

**Acceptance Scenarios**:

1. **Given** point mode is selected, **When** the researcher changes the variable,
   time step, colormap or projection, **Then** the plot is redrawn in point mode with
   the new selection.
2. **Given** point mode is selected and the view is zoomed into a region, **When** the
   researcher switches between point and polygon mode, **Then** the current zoom extent
   is preserved.
3. **Given** point mode is selected, **When** the researcher zooms or pans, **Then** the
   plot updates in point mode with the same responsiveness as polygon mode.
4. **Given** point mode is selected, **When** the researcher opens a different dataset,
   **Then** the new dataset is shown in point mode.

---

### Edge Cases

- **Zoomed in far on a coarse grid**: the points become far apart and the gaps between
  them show the empty background. This is expected and is not filled in.
- **Cells with missing values**: they are left out of the point view, the same way they
  are left blank in the polygon view.
- **Cells that cross the map's wrap-around edge** (for example, the date line in a
  global map): point mode leaves these cells out, exactly as polygon mode does. Both
  modes therefore show the same set of cells, and report the same value range when
  nothing else differs.
- **Several cells landing in one pixel** (zoomed far out on a fine grid): the pixel shows
  the average of their values, the same way the polygon view combines them.
- **No dataset open**: the rendering option can still be chosen, and the choice is used
  when a dataset is opened.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The application MUST offer a rendering mode control with exactly two
  choices: "Polygons" (cells drawn as filled shapes) and "Points" (each cell drawn as a
  single point at its center).
- **FR-002**: "Polygons" MUST be the default mode when the application starts, and the
  plot drawn in that mode MUST match the plot drawn before this feature existed.
- **FR-003**: In point mode, the application MUST draw one point for every cell that
  polygon mode draws. That means every cell with a value, except cells that cross the
  map's wrap-around edge and cells that are not visible in the current projection (for
  example, the far side of the globe in Orthographic). Each point is placed at the
  cell's center and colored by the cell's value using the current
  colormap. Each point MUST cover exactly one screen pixel at every zoom level.
- **FR-004**: Changing the rendering mode MUST redraw the current variable and time step
  in the new mode without the researcher having to reopen or reselect anything.
- **FR-005**: The chosen rendering mode MUST stay in effect across changes of variable,
  time step, colormap and projection, across zoom and pan, and when another dataset is
  opened, until the researcher changes it.
- **FR-006**: Switching the rendering mode MUST keep the current zoom extent.
- **FR-007**: In point mode, the color legend MUST show the range of values in the
  current view, as it does in polygon mode.
- **FR-008**: The rendering mode control MUST match the look and behavior of the
  existing display controls (variable, time step, colormap and projection), and MUST be
  usable from the keyboard.
- **FR-009**: The status display MUST show the current rendering mode along with the
  variable and time step.

### Key Entities

- **Rendering Mode**: How cell values are drawn on the plot. It is one of two values:
  Polygons (the default) or Points. Only one mode applies at a time, and it is kept for
  the whole session.
- **Cell Center**: The single map position that stands for a cell in point mode. Each
  cell that has a value has one center.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: A researcher can switch an open plot between polygons and points in one
  action. Switching to points shows the redrawn plot within 2 seconds for a grid of up
  to 1 million cells. Switching back to polygons takes no longer than drawing the same
  view in polygon mode took before this feature, on the same dataset and machine.
- **SC-002**: For grids of 1 million cells or more, opening a variable or changing the
  time step in point mode takes at most half as long as in polygon mode, on the same
  dataset, view and machine.
- **SC-003**: Zooming and panning in point mode is at least as responsive as in polygon
  mode on the same dataset.
- **SC-004**: With polygon mode selected, every plot is pixel-identical to the plot the
  application produced before this feature, for the same dataset, variable, time step,
  colormap, projection and view.
- **SC-005**: In 100% of the following changes, the selected mode is still in effect
  afterwards: variable, time step, colormap, projection, zoom, pan, opening another
  dataset.

## Assumptions

- The rendering mode is a session setting. It is not saved between runs of the
  application.
- The point size is fixed at one screen pixel. Points do not grow when the view is
  sparse, and the researcher cannot change the size. Automatic sizing and a size
  control are both out of scope for this feature.
- Point mode applies only to the cell-centered variables the application already
  plots. Drawing node-centered or edge-centered data as points is out of scope.
- Point mode uses the same rasterizing library the application already uses for
  polygons (datashader, as named in the request), so it adds no new dependency.
- Each cell's center position is already available from the opened dataset's grid
  description, so no extra input is needed from the researcher.
- The mode control lives with the other display controls (variable, time step,
  colormap, projection), not in a separate menu or dialog.
