# F007 evidence

| Criterion | Result | Evidence |
|---|---|---|
| View mode: dragging a tile moves nothing | Pass. The tile's box was the same before and after a 300 px drag | [view-mode-after-drag.jpg](view-mode-after-drag.jpg), [checks.txt](checks.txt) |
| Edit mode: a tile moved to the top and made full width stays there after Done and a reload | Pass. Saved as `x=0 y=0 w=12` | [edit-moved-top-full-width.jpg](edit-moved-top-full-width.jpg), [after-done-and-reload.jpg](after-done-and-reload.jpg) |
| Cancel with unsaved changes brings back the last saved layout | Pass | [unsaved-change-before-cancel.jpg](unsaved-change-before-cancel.jpg), [after-cancel.jpg](after-cancel.jpg), [checks.txt](checks.txt) |
| Overlap, a missing chart, an unknown chart id or `x + w > 12`: refused with a clear error, nothing changes | Pass. All four return 422 with a message, and the saved layout is unchanged | [checks.txt](checks.txt) |
| A bar tile switched to line in edit mode opens as a line chart next time | Pass | [edit-tile-dialog.jpg](edit-tile-dialog.jpg), [reopened-as-line.jpg](reopened-as-line.jpg) |
| A one-row result: only KPI and the other fitting types are enabled | Pass. The KPI query has no `x` column, so only KPI is enabled | [one-row-type-menu.jpg](one-row-type-menu.jpg) |
| Narrower than the medium width: tiles stack in reading order, "Edit layout" hidden | Pass. At 600 px the tiles stack in saved order, with no "Edit layout" | [narrow-window.jpg](narrow-window.jpg) |
| Resizing redraws the chart without a network request | Pass. 0 `/api` requests while resizing | [checks.txt](checks.txt) |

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
