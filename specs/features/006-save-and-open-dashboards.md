# F006: Save and Open Dashboards

## Status
done. Evidence: [F006](../evidence/F006/README.md)

## Source
Milestone M2 in [`../product.md`](../product.md) ("saves charts into a dashboard template that reruns on current data whenever it's opened").

## Objective
A user keeps a chart they got from a question or from hand-written SQL by saving it to a dashboard. Opening the dashboard later reruns every saved query, so the charts show the data as it is now, without asking the AI again.

## Scope
- Included: dashboards on one connection, saving a chart from a result, the dashboards list, opening a dashboard (every chart reruns), refresh, renaming and deleting a dashboard, removing a chart, deleting a connection that dashboards use (normal and forced).
- Excluded: drag, resize, and changing a tile's title or chart type (F007); the date filter (F008); sharing, logins and viewer access (M3); approval of charts (M5); exporting; scheduled refresh; storing results.

## Requirements
- FR-1: After a query runs successfully, in the answer panel or the SQL runner, the user can choose "Save to dashboard". This works whether the SQL came from the AI, from the AI and then edited, or was written by hand.
- FR-2: The save dialog asks for a title (it starts as the chart spec's title) and a dashboard. The user picks one of the dashboards on the same connection or types a new dashboard name.
- FR-3: What gets saved is the SQL that produced the result on screen, the chart spec with the chart type currently shown, and the title. If no chart fits the result, the tile is saved as a table. If the SQL was edited after its last run, the saved SQL is the last one run, and the dialog says so.
- FR-4: A new chart goes to the bottom of the dashboard at a default size of half the width.
- FR-5: The Dashboards page lists every dashboard with its name, its connection and its number of charts, newest first. It has a link to each dashboard.
- FR-6: Opening a dashboard shows every tile at once in its saved position. Each tile reruns its SQL on its own and shows a loading state. A tile that fails shows the error without affecting the others. At most 4 tile queries run at the same time.
- FR-7: Every rerun goes through the SQL guard and the read-only executor (F003). The saved chart spec is checked again against the new result (F005). If it no longer fits, the tile shows the table with a note.
- FR-8: Each tile can show its SQL and its table on demand. A row-capped result shows the same notice as in F003.
- FR-9: A Refresh button reruns every tile. The time the dashboard last ran is shown.
- FR-10: The user can rename a dashboard, delete it after a confirmation, and remove one chart from it after a confirmation.
- FR-11: Deleting a connection that dashboards use is refused. The refusal names those dashboards. The user can then confirm a forced delete, which removes the connection together with those dashboards and their charts.

## Business Rules and Constraints
- A dashboard belongs to exactly one connection, and every chart on it runs there. This is the owner's decision.
- Result rows are never stored. A dashboard stores SQL text, a chart spec, a title and grid positions.
- A rerun makes no AI call, so the free-tier rule (F004) does not apply. Dashboards work on any connection, like hand-written SQL in F003.
- The SQL is stored as it was written and guarded on every run, so later improvements to the guard apply to saved charts too.
- Dashboard names are unique, 1 to 100 characters. Chart titles are 1 to 200 characters. Saved SQL is at most 20,000 characters. A dashboard holds at most 24 charts.
- Capabilities: foundations Part B, "Dashboard grid" (the grid is used read-only here) and "SQL guard".

## Acceptance Criteria
- Given an answer showing a bar chart, when the user saves it to a new dashboard "Weekly sales", then the dashboard appears on the Dashboards page with 1 chart.
- Given hand-written SQL that ran in the SQL runner, when the user saves it, then it is saved the same way, with the chart type shown at that moment.
- Given a result where no chart fits, when it is saved, then the dashboard shows it as a table.
- Given edited SQL that was not run again, when the user opens the save dialog, then the dialog says the last run SQL will be saved.
- Given a saved dashboard whose source rows have since changed in the database, when it is opened, then the tiles show the new values.
- Given a saved chart whose column was renamed in the database, when the dashboard is opened, then that tile shows the SQL error, and the other tiles still load.
- Given a saved chart whose result no longer fits its chart spec, when the dashboard is opened, then that tile shows the table with a note.
- Given a dashboard on a connection that is not sample data, with `LLM_TIER=free`, when it is opened, then every tile runs and no AI provider is called.
- Given a saved SQL that the guard now rejects, when the dashboard is opened, then that tile shows the guard's reason and nothing runs.
- Given a connection used by two dashboards, when the user deletes it, then the delete is refused with both names; when the user confirms the forced delete, then the connection and both dashboards are gone.
- Given a dashboard name that already exists, when the user saves with that name as a new dashboard, then a clear error appears and nothing is saved.
- Given a dashboard that already has 24 charts, when the user saves another chart to it, then a clear error appears.
- Given a dashboard id or chart id that does not exist, when it is requested, then the API returns 404 with the error body.

## Dependencies
- F003: the guard, the executor and the result shape that every rerun uses.
- F005: the chart spec, its check, and `ResultChart`, which every tile reuses.
- Foundations Part B: "Dashboard grid" (react-grid-layout, used read-only here).

## Technical Approach
- New api module `dashboards`, which uses `connections`, `sqlguard` and `charts` only through their public `__init__`. See [architecture](../../docs/architecture.md), "Dashboards (M2)".
- The new connection-usage hook lets `connections` list the dashboards that use a connection without importing `dashboards`. The details are in architecture.
- Web: new `features/dashboards/` with the list page, the dashboard page and the save dialog. The "Save to dashboard" button lives in `SqlRunner`, so the answer panel and the SQL runner share it. The grid is react-grid-layout with dragging and resizing turned off. Its CSS is imported once in `app/`.
- Each tile is a TanStack Query query keyed by chart id. A small limiter in the feature keeps at most 4 running at once.
- Routes `/dashboards` and `/dashboards/:id`, and a "Dashboards" link in the main navigation.

## Data and API Impact
- Migration `0003`, additive:
  - `dashboards`: `id`, `name` (unique), `connection_id` (FK to `connections`, `ON DELETE CASCADE`), `created_at`, `updated_at`.
  - `dashboard_charts`: `id`, `dashboard_id` (FK, `ON DELETE CASCADE`), `title`, `sql`, `chart_spec` (JSONB, nullable: null means a table tile), `x`, `y`, `w`, `h` (integers), `created_at`.
- Endpoints, all under `/api`:
  - `GET /dashboards`, `POST /dashboards` (`{name, connection_id}`), `GET /dashboards/{id}` (dashboard plus its charts and positions), `PATCH /dashboards/{id}` (`{name}`), `DELETE /dashboards/{id}`.
  - `POST /dashboards/{id}/charts` (`{title, sql, chart_spec}`). It returns the chart with its position.
  - `DELETE /dashboards/{id}/charts/{chart_id}`.
  - `POST /dashboards/{id}/charts/{chart_id}/run`. It returns `{result, chart, chart_note}` or `{error}`, the same fields `POST /questions` uses.
- `DELETE /connections/{id}` changes:
  - Without `?force=true`, a used connection now returns `409` with `code: connection_in_use` and a `dashboards: [{id, name}]` field.
  - With `?force=true`, it deletes the connection, and the cascade removes its dashboards.
- **Migration-sensitive:** the cascade means a forced connection delete removes saved dashboards. The API allows it only with `force=true`, after the user has seen the list.

## Testing and Verification
- API: create, list, rename and delete a dashboard. Save a chart, including to a full dashboard and under a duplicate name. Run a tile: success, guard rejection, SQL error, and a spec that no longer fits. Delete a connection without force (409 with the list) and with force (cascade). 404s. Check that no provider is called on a rerun.
- Unit: request validation (lengths, limits) and choosing the default position.
- Web:
  - The save dialog: new and existing dashboard, and the note about the last run SQL.
  - The list page.
  - Dashboard tiles: loading, error and table fallback, with the chart library stubbed as in F005.
  - The connection delete flow with the 409 list and the forced delete.
- Browser, at `http://localhost:8080`: save three sample answers, reload, change a value in `sampledb` through a superuser `psql`, and reopen the dashboard to see the new value.
- `bin/dev test`, `bin/dev lint`, `bin/dev typecheck`, `bin/dev migrate upgrade head`.

## Risks and Open Questions
- The SQL that was right when saved can become wrong after the schema changes. The tile shows the error and the SQL. Repairing it automatically is not in M2.
- Twenty-four tiles on a slow database can take a while even 4 at a time. Each query keeps the 15 s timeout, and slow tiles do not block the others.
- Opening a dashboard runs real queries on the user's database each time. That is the intent ("current data"), and the limit of 4 at a time keeps the load modest.
