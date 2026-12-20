# F008 evidence

| Criterion | Result | Evidence |
|---|---|---|
| Revenue by product type with `order_date`, one month: totals match the same SQL with that month's `WHERE` by hand | Pass. January 2026, rows identical | [checks.txt](checks.txt) |
| KPI of total revenue with a date column: the range total only | Pass. 32,002.50 for all dates, 11,500.75 for January, the same as by hand | [checks.txt](checks.txt), [link-with-january-range.jpg](link-with-january-range.jpg) |
| A chart saved with "No date filter" shows all data with the note | Pass | [link-with-january-range.jpg](link-with-january-range.jpg) |
| SQL reading the date table twice (self-join) or inside a `UNION`: runs unfiltered with the note | Pass, both | [link-with-january-range.jpg](link-with-january-range.jpg), [checks.txt](checks.txt) |
| Only `from`: rows on and after it, no upper bound | Pass. The filtered SQL has only `>= 2026-02-01` | [checks.txt](checks.txt) |
| `to = 2026-03-31` on a timestamp column includes 23:00 that day | Pass. Sum 11 (10:00 on the 30th and 23:00 on the 31st); the 00:30 row on 1 April is out | [checks.txt](checks.txt) |
| A link with `?from=2026-01-01&to=2026-01-31` sets the range and filters every tile | Pass | [link-with-january-range.jpg](link-with-january-range.jpg), [range-picker-open.jpg](range-picker-open.jpg) |
| Reopened from the Dashboards page: empty range, all data | Pass | [reopened-all-dates.jpg](reopened-all-dates.jpg) |
| `from` after `to`, or a malformed date: 422, nothing runs | Pass. Also a timestamp instead of a date | [checks.txt](checks.txt) |
| Saving a date column not in a table the SQL reads, or not a date: refused with a clear error | Pass, both (422) | [checks.txt](checks.txt) |
| SQL reading no table with a date column (`SELECT 1`): only "No date filter" offered | Pass | [select-1-no-date-filter.jpg](select-1-no-date-filter.jpg) |

The timestamp check used a temporary table `f008_events` in the sample database, created with three rows and
dropped afterwards.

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
