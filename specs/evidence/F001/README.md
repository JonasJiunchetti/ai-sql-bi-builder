# F001 evidence

Checked on 2026-12-13 against the running stack. This feature has no screen, so the proof is terminal
output. Chrome only confirms that the app still loads with the new service running.

| Criterion | Result | Evidence |
|---|---|---|
| CSV present, new volume: 100 rows, dates from 2025-12-01 to 2026-11-30 | Pass. 100 rows; the dates present run from 2025-12-01 to 2026-11-29, inside the range | [data.txt](data.txt), [up.txt](up.txt) |
| No CSV: whole stack healthy, log explains the empty table | Pass. Tested with a new volume in a checkout whose CSV was moved away, not in a separate clone | [no-csv.txt](no-csv.txt) |
| `sample_reader` is denied `INSERT`, `UPDATE`, `DELETE`, `CREATE TABLE` | Pass. Temporary tables are denied too | [reader-role.txt](reader-role.txt) |
| `reset-sampledb`: unconfirmed changes nothing; confirmed leaves the app database untouched | Pass. Volume creation times and the app migration compared | [reset.txt](reset.txt) |
| App still loads in Chrome | Pass | [app-healthy.jpg](app-healthy.jpg) |
