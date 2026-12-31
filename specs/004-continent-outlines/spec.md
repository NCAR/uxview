# Feature Specification: Continent Outlines Overlay

**Feature Branch**: `004-continent-outlines` (not yet created)

**Created**: 2026-12-31

**Status**: Draft

**Input**: User description: "Add the ability to display continental outlines on top of the rendered data. Create an overlays menu that allows the selection of continental boundaries, enabled by default"

## Overview

The viewer shows a variable's values as colored cells on a map projection, but nothing on the map shows where land is. Researchers have to work out where they are from the shape of the data alone, which is hard when zoomed in or when the field has no strong land–sea contrast.

This feature draws the continents' outlines (coastlines) and the borders between countries as lines on top of the plotted data. A new **Overlays** menu has a **Continental Boundaries** item that turns these lines on or off together. They are on by default. The menu gives later overlays (for example latitude/longitude grid lines) an obvious home, but this feature adds only continental boundaries.

## Clarifications

### Session 2026-12-31

- Q: What color should the continent outlines be drawn in so they stay visible on top of the data? → A: A thin black line.
- Q: Should "continental boundaries" mean only coastlines, or should it also include the borders between countries? → A: Coastlines plus country borders, both shown and hidden together by the one **Continental Boundaries** item.
- Q: How closely must the outlines follow the real coast when zoomed into a small region, given that more detail makes pan and zoom slower? → A: Detail changes with zoom: coarse outlines at the full-globe view, detailed outlines when zoomed into a region.
- Q (raised in planning): Points-mode redraws take about 14 ms, so the outlines' fixed cost breaks a pure 20% limit; how should SC-003 be stated? → A: At most 20% **or** 25 ms longer, whichever is larger.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - See where the continents are (Priority: P1)

A researcher opens a dataset. The plot appears with the continents outlined on top of the data, so they can immediately see which values lie over land, sea, or a particular coast. They don't have to change any setting.

**Why this priority**: This is the core value: geographic context on every plot, with no extra steps.

**Independent Test**: Open any global dataset with default settings. Confirm continent outlines are drawn over the data and line up with the true coastlines.

**Acceptance Scenarios**:

1. **Given** the viewer has just started, **When** the user opens a dataset, **Then** the first plot shows continent outlines drawn on top of the data.
2. **Given** outlines are shown, **When** the user looks at a known coastline (for example the Atlantic coasts of Africa and South America), **Then** the outline lies along the real coastline in the current projection.
3. **Given** outlines are shown, **When** the data has cells over a coast, **Then** the outline is drawn above those cells, not hidden beneath them.
4. **Given** outlines are shown, **When** the user looks at a land border (for example between France and Spain), **Then** the country border is drawn in the same style as the coastlines.

---

### User Story 2 - Outlines follow every view change (Priority: P1)

As the researcher zooms, pans, changes projection, switches between Polygons and Points, or changes variable, time step or colormap, the outlines stay correctly placed over the data.

**Why this priority**: An outline that drifts from the data, or vanishes after a view change, is worse than no outline. This is part of the core value.

**Independent Test**: With outlines on, zoom into a coastline, pan, change projection, switch render mode and change the time step. After each change, confirm the outline still lines up with the coast.

**Acceptance Scenarios**:

1. **Given** outlines are shown, **When** the user zooms or pans, **Then** the outlines are redrawn for the new view and still line up with the data.
2. **Given** outlines are shown, **When** the user selects another projection, **Then** the outlines are drawn in that projection.
3. **Given** outlines are shown, **When** the user switches between Polygons and Points, or changes variable, time step or colormap, **Then** the outlines remain visible and correctly placed.
4. **Given** the Orthographic projection (a globe seen from space), **When** outlines are shown, **Then** only the coastlines on the visible side of the globe are drawn.

---

### User Story 3 - Turn outlines off and on (Priority: P2)

A researcher wants to see the raw data without lines over it, for example to inspect values right at the coast. They open the **Overlays** menu and uncheck **Continental Boundaries**; the outlines disappear and the data is unchanged. Checking it again brings them back.

**Why this priority**: Needed so the outlines never get in the way, but the default (on) already delivers the main value.

**Independent Test**: Toggle **Overlays → Continental Boundaries** off and on with a dataset open. Confirm the outlines disappear and reappear and the data underneath is unchanged.

**Acceptance Scenarios**:

1. **Given** outlines are shown, **When** the user unchecks **Overlays → Continental Boundaries**, **Then** the outlines disappear and the plotted data looks exactly as it would without the feature.
2. **Given** outlines are hidden, **When** the user checks the item again, **Then** the outlines reappear for the current view.
3. **Given** outlines are hidden, **When** the user zooms, pans, changes projection or opens another dataset, **Then** the outlines stay hidden until the user turns them back on.
4. **Given** the menu is open, **When** the user looks at **Continental Boundaries**, **Then** a check mark shows whether outlines are currently on.

---

### Edge Cases

- **No dataset open**: the item can be toggled. The setting applies to the next plot; nothing is drawn on the empty view.
- **Lines crossing the 180° meridian**: outlines that cross the map's edge (for example around Russia's far east or Fiji) must not produce lines streaking across the whole map.
- **Data that covers only part of the globe**: outlines are still drawn wherever they fall in the current view, including over empty areas with no data.
- **Deep zoom**: when zoomed to a region only a few hundred kilometres across, outlines switch to detailed data and follow the coast to within about 10 km (SC-002), not a few straight segments. At wide views coarse outlines are used so redraws stay fast (SC-003).
- **No internet connection**: outlines must still appear. The viewer must not need to download anything to draw them.
- **Colormaps where the outline color blends in**: the outline is black, so it is hard to see over the darkest parts of a colormap (for example the low end of viridis). This is accepted; the user can turn outlines off or pick another colormap.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The main window MUST have an **Overlays** menu in its menu bar, after the **File** menu.
- **FR-002**: The **Overlays** menu MUST contain a checkable item named **Continental Boundaries**.
- **FR-003**: **Continental Boundaries** MUST be checked (outlines on) every time the viewer starts.
- **FR-004**: While **Continental Boundaries** is checked, every plot MUST show the continent outlines drawn on top of the data.
- **FR-005**: While it is unchecked, plots MUST look exactly as they would without this feature.
- **FR-006**: Outlines MUST be placed correctly for the current projection, zoom and pan, in both render modes, and after variable, time-step, colormap, projection, render-mode and dataset changes.
- **FR-007**: Toggling the item MUST update the current plot immediately, keeping the current zoom and pan, without reloading the data.
- **FR-008**: Outlines MUST NOT draw spurious lines across the map where a coastline crosses the edge of the projection (for example the 180° meridian). In the Orthographic projection only the visible side of the globe is drawn.
- **FR-009**: Outlines MUST be available without an internet connection. The data they need must be part of the installed viewer.
- **FR-010**: Outlines MUST be drawn as thin black lines, and MUST NOT hide the colors of the data beneath them more than the line's own width.
- **FR-010a**: The outline detail MUST depend on the current view: coarse outlines when the whole globe (or most of it) is visible, detailed outlines when zoomed into a region. The switch happens automatically on zoom; the user does not choose a detail level.
- **FR-011**: The **Overlays** menu and its item MUST be usable from the keyboard (menu access key and arrow keys), like the existing **File** menu.
- **FR-012**: The README MUST mention the outlines and the **Overlays** menu.

### Key Entities

- **Overlay**: a layer of map features drawn above the data, which the user can show or hide. It has a name shown in the menu and an on/off state. This feature defines one overlay, **Continental Boundaries**, on by default.
- **Continent outlines**: the coastlines of the world's land masses and the land borders between countries, in geographic coordinates, shipped with the viewer. Both are drawn in the same style and switched by the same menu item.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: With default settings, 100% of plots show continent outlines without the user changing anything.
- **SC-002**: Outlines line up with the true coastline and country borders to within 1 screen pixel at the full-globe view, and to within about 10 km when zoomed to a region about 500 km across, in every available projection.
- **SC-003**: Pan and zoom remain responsive with outlines on: on a dataset of at least 1M cells, a pan or zoom redraw takes no more than 20% longer, or no more than 25 ms longer, than with outlines off, whichever allowance is larger. (The 25 ms allowance covers Points mode, whose redraws are so fast that a fixed cost of a few milliseconds is a large percentage.)
- **SC-004**: Turning outlines on or off updates the plot within 0.5 s on a dataset of at least 1M cells.
- **SC-005**: Outlines appear on a machine with no internet connection, including the first time the viewer is ever run there.
- **SC-006**: With outlines off, the plot is identical, pixel for pixel, to the plot without this feature.

## Assumptions

- "Continental boundaries" means coastlines (the outlines of land masses, including large islands) plus land borders between countries. Disputed borders are drawn as the chosen dataset shows them. Lakes, rivers, state/province borders and grid lines are out of scope; they could be added later as further items in the same **Overlays** menu.
- The on/off choice is not remembered between launches. Outlines start on every time (FR-003). A command-line option for it is out of scope.
- The outline color and width are fixed. Letting the user change them is out of scope.
- Datasets are on Earth, in longitude and latitude, as for all existing features.
- The outline data is a widely used public-domain world coastline and country-border dataset, at a coarse and a detailed level together meeting SC-002. Which datasets, how many levels and the zoom at which detail switches are planning decisions.
- The outline data will be loaded and prepared with GeoPandas, which the viewer already depends on (user decision; recorded here for planning).
- The viewer already depends on a mapping library that can draw coastlines; whether its data can be bundled for offline use is a planning question.
