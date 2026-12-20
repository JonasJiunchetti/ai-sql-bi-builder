# F005 evidence

| Criterion | Result | Evidence |
|---|---|---|
| "Total revenue by product type": a bar or pie chart with three categories matching the table | Pass. Asked through the fake provider | [revenue-by-product-type.jpg](revenue-by-product-type.jpg) |
| "Revenue by month": line, area or bar with the months in time order | Pass for the chart code: a saved line spec over SQL that returns the months newest first is drawn Jan, Feb, Mar. The question itself was not asked (no real model) | [revenue-by-month.jpg](revenue-by-month.jpg), [checks.txt](checks.txt) |
| "What is the total revenue?": a KPI with one formatted number | Pass for the chart code: a saved KPI spec shows 32,002.5. Through the fake provider, "How many products are there?" gives a KPI too | [total-revenue.jpg](total-revenue.jpg), [kpi-products.jpg](kpi-products.jpg) |
| A spec naming a missing column or a non-numeric `y`: the table and the note | Pass. Automated tests. Also seen on a dashboard tile whose `y` became text (F006) | [automated-tests.txt](automated-tests.txt), [../F006/renamed-column-no-fit-guard.jpg](../F006/renamed-column-no-fit-guard.jpg) |
| Switching type redraws from the same data without a network request | Pass. Bar to pie to line: 0 `/api` requests | [switched-to-line.jpg](switched-to-line.jpg), [checks.txt](checks.txt) |
| A missing value shows a gap, not zero | Pass. February is NULL and the line breaks there | [missing-value.jpg](missing-value.jpg) |
| A value containing HTML shows as text in tooltips and labels | Pass. Label and tooltip show the markup as text, and no script dialog opened | [html-as-text.jpg](html-as-text.jpg) |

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
