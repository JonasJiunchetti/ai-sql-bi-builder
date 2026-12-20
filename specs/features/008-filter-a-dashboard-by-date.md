# F008: Filter a Dashboard by Date

## Status
done. Evidence: [F008](../evidence/F008/README.md)

## Source
Milestone M2 in [`../product.md`](../product.md) ("reruns on current data"). The owner decided at `/plan-dev M2`:
- one date range filters every chart;
- the range is added to the `WHERE` of each chart's SQL;
- the user picks each chart's date column when saving it;
- a dashboard always opens on all data.

## Objective
A manager narrows a whole dashboard to one period, such as last month for a monthly meeting, without asking again or saving new charts.

## Scope
- Included: choosing a date column when saving a chart, and changing it later; a date range picker on the dashboard; adding the range to each chart's SQL; a note on each tile the range does not apply to; keeping the range in the page URL.
- Excluded: a stored or relative default range (the owner chose that a dashboard always opens on all data), filters other than dates, a different range per chart, time-of-day precision, and comparison periods.

## Requirements
- FR-1: The save dialog (F006) offers a "Date column" select. It lists the date and timestamp columns of the tables the SQL reads, as `table.column`, with schema-qualified names when needed. It also offers "No date filter". When there is exactly one candidate, it is preselected.
- FR-2: The tile menu lets the user change a saved chart's date column, or set none, with the same list.
- FR-3: The dashboard has a date range control: a shadcn Calendar in range mode inside a Popover, plus a "Clear" button. It starts empty, which means all data, every time the dashboard is opened.
- FR-4: Either end may be left open, giving "from" only or "until" only. Both ends are whole dates, and both are included.
- FR-5: Changing the range reruns every tile with it. The range is stored in the page URL (`?from=YYYY-MM-DD&to=YYYY-MM-DD`), so reloading or copying the link keeps it. Nothing about the range is saved in the database.
- FR-6: A tile with no date column, or whose SQL cannot take the condition safely, runs unfiltered and shows a visible note: "The date range does not apply to this chart". It is never filtered by a guess.
- FR-7: A filtered tile can show the SQL that actually ran, with the date condition added.

## Business Rules and Constraints
- The condition is `column >= from AND column < to + 1 day`. It is added to the `WHERE` of the query level that reads the chosen table, so it filters before any aggregation.
- The condition is placed only when the chosen table is read exactly once in the whole query, outside a set operation (`UNION`, `INTERSECT`, `EXCEPT`). If the table has an alias there, the alias is used. Anything else leads to the FR-6 note.
- Dates arrive as validated `date` values and enter the SQL as typed literals built by sqlglot, never by joining strings. The rewritten SQL then passes the full guard again.
- The date column is checked against the connection's schema when it is saved. It must belong to a table the SQL reads and have a date or timestamp type.
- `timestamptz` columns are compared using the user database's session time zone. The UI says "dates as stored in the database".
- If `from` is after `to`, the request is refused (422), and the picker prevents it in the first place.
- Capabilities: foundations Part B, "Date-range picker (web)" and "Date filter injected into saved SQL".

## Acceptance Criteria
- Given a chart of revenue by product type, saved with date column `supply_chain_products.order_date`, when the range is set to one month, then the totals match the same SQL with that month's `WHERE` written by hand.
- Given a KPI of total revenue with a date column, when a range is set, then the KPI shows the total for that range only.
- Given a chart saved with "No date filter", when a range is set, then it shows all data with the note.
- Given SQL that reads the date column's table twice (for example a self-join) or inside a `UNION`, when a range is set, then the tile runs unfiltered with the note.
- Given a range with only `from`, when it is applied, then rows on and after that date are included and no upper bound is used.
- Given `to = 2026-03-31` and a timestamp column, when it is applied, then rows on 2026-03-31 at 23:00 are included.
- Given a dashboard opened through a link with `?from=2026-01-01&to=2026-01-31`, when it loads, then the range is set and every tile is filtered.
- Given the dashboard is reopened from the Dashboards page, then the range is empty and every tile shows all data.
- Given a run request with `from` after `to`, or a malformed date, then the API returns 422 and nothing runs.
- Given a save request naming a date column that is not in a table the SQL reads, or that is not a date or timestamp, then it is refused with a clear error.
- Given SQL that reads only tables without a date or timestamp column (for example `SELECT 1`), when the save dialog opens, then the select offers only "No date filter".

## Dependencies
- F006: saved charts, the save dialog, the tile menu and the run endpoint.
- Foundations Part B: "Date-range picker (web)" and "Date filter injected into saved SQL".
- The F001 sample table `supply_chain_products` has a made-up `order_date` (`date`) column. That column is enough to demo this feature.

## Technical Approach
- `sqlguard` gets two pure functions next to the guard, both exported from its `__init__`:
  - one returns the tables a SQL text reads, for the date-column candidates;
  - one adds the date range to a SQL text and reports whether it was placed.
  Only `sqlguard` imports sqlglot.
- `dashboards`, on run: add the range if the chart has a date column, guard the result, execute it, and return a `date_filter: "applied" | "not_applicable"` field with the result.
- The candidate columns come from the tables read by the SQL, joined with `connections.read_schema`, keeping the `date` and `datetime` kinds.
- Web: shadcn `calendar` and `popover` are added with `bin/dev npm exec shadcn add ...`. The range lives in the URL search params through React Router, and every tile query key includes it.

## Data and API Impact
- Migration `0004`, additive: a nullable `date_column` on `dashboard_charts`. It holds a JSON object `{schema, table, column}`, and null means no date filter.
- `POST /api/dashboards/{id}/charts` accepts `date_column`.
- A new `PATCH /api/dashboards/{id}/charts/{chart_id}` with `{date_column}` changes it outside edit mode. F007's layout endpoint is left as it is.
- `POST /api/dashboards/{id}/charts/{chart_id}/run` accepts `{from?, to?}` as ISO dates. It returns `date_filter` and, when the filter applied, the SQL that ran.
- `POST /api/dashboards/date-columns` with `{connection_id, sql}` returns the candidate columns. It accepts only SQL that passes the guard.

## Testing and Verification
- Unit (sqlguard), with a table of cases, each asserting the placed condition or "not applicable":
  - simple SELECT, an alias, a join, a CTE that reads the table, and a subquery;
  - a self-join, a `UNION`, and a table that is not read;
  - an existing `WHERE` combined with `AND`, and grouping with `HAVING`;
  - open-ended ranges and date literal rendering.
  The rewritten SQL must also pass the guard.
- API:
  - a filtered run on the sample connection compared with hand-written SQL;
  - the not-applicable note;
  - 422 on a bad range;
  - date-column validation on save and on PATCH;
  - the candidates endpoint.
- Web: the picker sets the URL and reruns the tiles; the URL range is restored on load; reopening from the list clears it; the note is shown; and the select in the save dialog includes the preselection.
- Browser, at `http://localhost:8080`: a sample dashboard filtered to one month, with the numbers checked against the table of a hand-written query.
- `bin/dev test`, `bin/dev lint`, `bin/dev typecheck`, `bin/dev migrate upgrade head`.

## Risks and Open Questions
- The safe-placement rule leaves some valid queries unfiltered, such as self-joins and unions. The note makes this visible. Widen the rule only for cases contacts actually hit.
- Filtering a table that a query reads through a `LEFT JOIN` changes the join's meaning, because rows without a match drop out. Accepted for M2 and recorded here. The SQL that ran is visible on the tile (FR-7).
- Users pick the date column themselves. If they pick the wrong one, for example a ship date instead of an order date, the numbers are correct for that column but not what they meant. The date column is shown in the tile menu.
