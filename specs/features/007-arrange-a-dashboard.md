# F007: Arrange a Dashboard

## Status
done. Evidence: [F007](../evidence/F007/README.md)

## Source
Milestone M2 in [`../product.md`](../product.md) ("saves charts into a dashboard template"). The owner decided at `/plan-dev M2` that charts are dragged and resized.

## Objective
A user lays out a dashboard the way they will present it, by moving and resizing charts and adjusting each tile's title and chart type. The layout comes back the same way every time the dashboard is opened.

## Scope
- Included: an edit mode, dragging and resizing tiles, saving the layout, changing a tile's title and chart type, and responsive display on narrow windows.
- Excluded: editing a tile's SQL (save a new chart instead), colors or other styling, free-form placement outside the grid, separate layouts per screen size, and undo history.

## Requirements
- FR-1: The dashboard opens in view mode, where tiles cannot be moved. An "Edit layout" button switches to edit mode, and "Done" leaves it.
- FR-2: In edit mode, the user drags a tile by its handle and resizes it from a corner on a 12-column grid. Tiles never overlap. Other tiles move up to fill the space.
- FR-3: Leaving edit mode saves the layout in one request. A save that fails shows the error and keeps the user in edit mode with their changes. "Cancel" brings back the last saved layout.
- FR-4: Tiles are at least 3 columns wide and 2 rows tall, and at most 12 wide and 12 tall. A KPI tile can be as small as 2 by 2.
- FR-5: A chart redraws to fit its tile when the tile is resized, and when the window is resized.
- FR-6: In edit mode, each tile has a menu to change its title and to switch its chart type among the types that fit its result, using the F005 rules. These changes are saved with the layout.
- FR-7: Below the medium screen width, tiles stack in one column in their saved reading order (top to bottom, then left to right), and editing is turned off. Only the wide layout is stored.

## Business Rules and Constraints
- The stored layout is only `{i, x, y, w, h}` per tile, with no settings specific to the library (foundations Part B, "Dashboard grid").
- The api validates the whole layout before saving it:
  - every chart of the dashboard appears exactly once, with no unknown ids;
  - values are integers within the limits in FR-4, with `x + w <= 12`;
  - tiles do not overlap.
- A chart type change is checked by the api with the F005 rules against the columns of a fresh run of the chart's SQL (results are never stored, so the api reruns it on save). A type that does not fit, or a query that cannot run, is refused.
- Dashboard edits do not change the dashboard's connection or its SQL.

## Acceptance Criteria
- Given a dashboard in view mode, when the user drags a tile, then nothing moves.
- Given edit mode, when the user moves a tile to the top and makes it full width, then after "Done" and a page reload it is still at the top and full width.
- Given edit mode with unsaved changes, when the user clicks "Cancel", then the last saved layout returns.
- Given a layout request with an overlap, a missing chart, an unknown chart id or `x + w > 12`, when it is sent to the API, then it is refused with a clear error and nothing changes.
- Given a bar chart tile, when the user switches it to line and leaves edit mode, then it opens as a line chart next time.
- Given a result with one row, when the user opens the type menu, then only KPI and the other types that fit are enabled.
- Given a window narrower than the medium width, when the dashboard is opened, then the tiles stack in reading order and "Edit layout" is hidden.
- Given a tile being resized, then the chart inside redraws to the new size without a network request.

## Dependencies
- F006: dashboards, charts and their stored positions.
- Foundations Part B: "Dashboard grid" (react-grid-layout).

## Technical Approach
- Web: react-grid-layout in responsive mode inside `features/dashboards/`. Dragging and resizing are turned on only in edit mode, with a drag handle so that clicks inside a chart still work. The layout is kept in local state while editing.
- The shared chart hook redraws when its container changes size. If the F005 hook does not yet watch its container, F007 adds a `ResizeObserver` to it.
- The type menu reuses the fit rules from `shared/charts`.
- api: one endpoint replaces the whole layout, and the tile changes, in one transaction.

## Data and API Impact
- `PUT /api/dashboards/{id}/layout` with `{charts: [{id, x, y, w, h, title?, chart_type?}]}`. It returns the updated dashboard.
- No migration: F006 already stores `x`, `y`, `w` and `h`. A type change updates `chart_spec.type` in place.

## Testing and Verification
- Unit (api): layout validation for each rule (overlap, bounds, missing chart, unknown chart, duplicate chart).
- API: save a layout, type change accepted and refused, and a failed save leaves the layout unchanged.
- Web: view mode against edit mode, cancel, the type menu with its disabled types, and the narrow-window stacking, with the chart library stubbed. jsdom does not lay out the grid, so dragging is checked in the browser.
- Browser, at `http://localhost:8080`: drag, resize, reload, and narrow the window. Check that the charts redraw.
- `bin/dev test`, `bin/dev lint`, `bin/dev typecheck`.

## Risks and Open Questions
- react-grid-layout gives no explicit React 19 statement (foundations). If it fails, that is a foundations change request, not a workaround.
- Very tall tiles on a small screen can push other tiles out of view. The size limits keep this in check.
