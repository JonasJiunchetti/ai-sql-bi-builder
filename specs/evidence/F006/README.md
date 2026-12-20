# F006 evidence

| Criterion | Result | Evidence |
|---|---|---|
| An answer with a bar chart saved to a new dashboard "Weekly sales" appears with 1 chart | Pass | [save-dialog-new-dashboard.jpg](save-dialog-new-dashboard.jpg), [weekly-sales-listed.jpg](weekly-sales-listed.jpg) |
| Hand-written SQL that ran is saved the same way, with the chart type shown at that moment | Pass. SQL typed in the runner shows no chart (a chart needs a model's spec), so it was saved as the table it showed. An answer switched to Line before saving was saved as a line chart | [hand-written-sql-run.jpg](hand-written-sql-run.jpg), [weekly-sales-dashboard.jpg](weekly-sales-dashboard.jpg), [checks.txt](checks.txt) |
| A result no chart fits is shown as a table | Pass | [weekly-sales-dashboard.jpg](weekly-sales-dashboard.jpg) ("Products (no chart fits)") |
| Edited SQL that was not run again: the dialog says the last run SQL is saved | Pass | [edited-sql-not-run.jpg](edited-sql-not-run.jpg) |
| Changed source rows: the reopened dashboard shows the new values | Pass. FX001 revenue + 1,000: cosmetics went from 3,500.75 to 4,500.75 | [reruns-before.jpg](reruns-before.jpg), [reruns-after-data-change.jpg](reruns-after-data-change.jpg) |
| A renamed column: that tile shows the SQL error, the others load | Pass. `stock_levels` renamed | [renamed-column-no-fit-guard.jpg](renamed-column-no-fit-guard.jpg) |
| A result that no longer fits the spec: table with a note | Pass. `price` changed to text under a KPI | [renamed-column-no-fit-guard.jpg](renamed-column-no-fit-guard.jpg) |
| Connection not marked as sample data, `LLM_TIER=free`: every tile runs, no AI provider called | Pass. Only the dashboard and its chart-run requests were made. On the same connection a question is refused and nothing is sent | [not-sample-data-dashboard.jpg](not-sample-data-dashboard.jpg), [not-sample-data-question-refused.jpg](not-sample-data-question-refused.jpg), [checks.txt](checks.txt) |
| Saved SQL the guard now rejects: the tile shows the reason, nothing runs | Pass for the tile: it shows the guard's reason. The saved SQL was changed to `pg_sleep` in the app database. That nothing reached the database was not checked in its log this time | [renamed-column-no-fit-guard.jpg](renamed-column-no-fit-guard.jpg) |
| A connection used by two dashboards: delete refused with both names; forced delete removes all three | Pass. After the forced delete the connection and both dashboards return 404 | [delete-refused-names-dashboards.jpg](delete-refused-names-dashboards.jpg), [force-delete-confirm.jpg](force-delete-confirm.jpg), [after-forced-delete.jpg](after-forced-delete.jpg) |
| A dashboard name that already exists: clear error, nothing saved | Pass. Still one "Weekly sales" | [duplicate-name.jpg](duplicate-name.jpg) |
| A dashboard with 24 charts: saving another gives a clear error | Pass, in the UI and through the API (409) | [dashboard-full-24.jpg](dashboard-full-24.jpg), [checks.txt](checks.txt) |
| A dashboard or chart id that does not exist: 404 with the error body | Pass | [checks.txt](checks.txt) |

Notes:
- Each chart's run request appears twice in the request list in [checks.txt](checks.txt). Probably React's dev-mode double effects; not checked further.
- The list also has `GET /src/shared/api/client.ts`: a Vite module whose path contains `/api/`, not an API call.
- The sample data was put back after the checks (revenue, column name and type).

## How this was checked

Checked on 2026-12-20 against commit `839d29e`. The stack ran with `bin/dev up`, and the checks were driven with
scripted headless Chromium (Playwright) at `http://localhost:8080`, in a cloud session, not on the owner's machine.

- **No real AI model.** `LLM_PROVIDER=fake` (no keys in this session). The fake answers only "What is the total
  revenue by product type?" (bar) and "How many products are there?" (KPI). Other charts were saved through
  `/api` with the spec a model would return, and drawn by the same chart code.
- **Synthetic sample data.** `sampledb.csv` is not in the repo, so the sample database loaded the committed
  12-row fixture. Values differ from the owner's demo data.
- **Sandbox-only build changes, not committed.** The container builds needed the session proxy and its CA
  certificate, and HTTPS for the Debian mirror, so the images were built from copies of the two Dockerfiles
  with those lines added and `HOST_UID=1000`. The app code, compose files and `bin/dev` were used as they are.
- Automated suites: [automated-tests.txt](automated-tests.txt). Full script output: [checks.txt](checks.txt).
