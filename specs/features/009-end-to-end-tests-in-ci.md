# F009: End-to-End Tests in CI

## Status
done. Merged in #6; CI runs it on every pull request and push to `main`

## Source
- Small feature: "CI that runs lint, typecheck, unit tests and Playwright end-to-end tests for three user journeys, against a fake AI provider." Foundations change of 2026-12-19 ([foundations](../../docs/foundations.md) §0 rows 19 and 35 to 37, §4, §6.3, §10, Part B "LLM provider" fake-provider row and "Sample database" fixture row).

## Objective
Every pull request and every push to `main` shows whether the app still works from the user's side: it can add a connection, answer a question with SQL and a result, and save that result to a dashboard. No real LLM is called and no secret is needed, so CI is free, repeatable and safe on a public repo.

## Scope
- Included: the fake LLM provider and its settings guard; the committed synthetic sample-data fixture and the seed fallback; the root `e2e/` Playwright project with three journeys; `compose.e2e.yaml` and `bin/dev e2e`; `.github/workflows/ci.yml`; README and `.env.example` updates.
- Excluded: browsers other than Chromium; visual regression; e2e for F007 (arrange) and F008 (date filter), which add their own journeys when they land; prod images and deploy; coverage gates; running real LLM calls anywhere in CI.

## Requirements
- FR-1 (fake provider): `LLM_PROVIDER=fake` makes `get_chain()` use an in-process fake that implements `LLMProvider`, makes no network call, needs no key and has no fallback. Its name is shown as "Fake" and its model as "fake".
- FR-2: The fake answers a fixed table of questions, matched after trimming and lowercasing. At least: "What is the total revenue by product type?" (the AskPanel placeholder) returns SQL that groups `supply_chain_products` by `product_type` and sums `revenue_generated`, a bar chart spec, and a short explanation. Every canned answer passes `SqlAnswer`, the chart-spec check and the SQL guard.
- FR-3: Any other question raises `InvalidAnswer` with the usual user message, so a test never passes on an invented answer.
- FR-4: Settings refuse `LLM_PROVIDER=fake` (or `LLM_FALLBACK_PROVIDER=fake`) at startup unless `APP_ENV` is `local`, `test` or `ci`, with a message naming both variables.
- FR-5 (fixture): `infra/sampledb/fixtures/sampledb.fixture.csv` holds about 12 synthetic rows with the exact header of `sampledb.csv`, covering all three product types and dates in at least two months. `10-seed.sh` loads `sampledb.csv` if present, otherwise the fixture, and prints which file it loaded. The header check applies to both.
- FR-6 (e2e stack): `bin/dev e2e [playwright args]` runs the compose project `ai-sql-bi-builder-e2e` (`compose.yaml` + `compose.override.yaml` + `compose.e2e.yaml`) with `APP_ENV=test`, `LLM_PROVIDER=fake`, `LLM_FALLBACK_PROVIDER=` and proxy on `127.0.0.1:${E2E_PORT:-8081}`. It builds and starts the stack, waits until healthy, runs `alembic upgrade head` in the e2e api, runs Playwright in the `e2e` service, then removes that project's containers and volumes even when tests fail, and exits with Playwright's code. It never touches the dev project or its volumes.
- FR-7: The `e2e` service uses `mcr.microsoft.com/playwright:v1.66.1-noble`, runs as the host UID/GID, bind-mounts `./e2e`, keeps `node_modules` in a named volume, installs with `npm ci`, and reaches the app at `http://proxy`.
- FR-8 (journey 1, add a connection): from Connections, the user opens "Add connection", fills Name, Database `sampledb`, Host `sampledb`, Port `5432`, User `sample_reader` and its password, presses the test button and sees "The connection works.", saves, and sees the new connection in the list; opening it shows the `supply_chain_products` table in its schema.
- FR-9 (journey 2, ask): on a sample connection, the user types the FR-2 question, submits, and sees the generated SQL, a non-empty "Query result" table with one row per product type of the fixture, and the provider shown as Fake.
- FR-10 (journey 3, dashboard): after the FR-9 answer, the user opens "Save to dashboard", keeps or sets a title, chooses "New dashboard…", types a unique name and saves; opening Dashboards lists it with 1 chart; opening it shows the tile with that title and its rerun result.
- FR-11: Each spec creates what it needs, in the UI under test or through `/api` for preconditions outside that journey (for example the sample connection in journeys 2 and 3), with unique names, so specs run in any order and in parallel.
- FR-12 (CI): `.github/workflows/ci.yml` runs on `pull_request` and `push` to `main`, `permissions: contents: read`, concurrency per ref with cancel-in-progress, actions pinned by SHA. Job `checks`: prepare `.env`, then `bin/dev lint`, `bin/dev typecheck`, `bin/dev test`. Job `e2e`: prepare `.env`, `bin/dev e2e`, and upload `e2e/playwright-report/` and `e2e/test-results/` when it fails. Preparing `.env` copies `.env.example`, sets throwaway passwords, a Fernet key generated in a container, `APP_ENV=ci` and `LLM_PROVIDER=fake`, through `bin/dev ci-env`, shared by both jobs. `ci-env` refuses to overwrite an existing `.env`.

## Business Rules and Constraints
- The fake provider must not be reachable in prod (FR-4). It is a test double, not a feature.
- The free-tier data rule is unchanged: journeys 2 and 3 ask on a connection marked as sample data.
- No LLM key, repository secret or real dataset is used in CI.
- `sampledb.csv` stays gitignored; only the synthetic fixture is committed.

## Acceptance Criteria
- Given `LLM_PROVIDER=fake`, when the FR-2 question is asked through `/api` on a sample connection, then the response has the SQL, rows grouped by product type and provider "Fake", and no HTTP request leaves the api.
- Given `LLM_PROVIDER=fake`, when another question is asked, then the api answers with the invalid-answer error and runs nothing.
- Given `APP_ENV=prod` (any value other than local, test, ci) and `LLM_PROVIDER=fake`, when settings load, then they raise an error.
- Given no `sampledb.csv`, when the sampledb volume is new, then the fixture is loaded and the log says so; given the CSV exists, then the CSV is loaded as before.
- Given a fresh clone with only Docker and bash, when `cp .env.example .env` (plus a key) and `bin/dev e2e` run, then the three journeys pass and no `ai-sql-bi-builder-e2e` container or volume remains.
- Given the dev stack is running, when `bin/dev e2e` runs, then the dev stack keeps running on 8080 and its data is unchanged.
- Given a journey fails, then `bin/dev e2e` exits non-zero and the report and trace are in `e2e/playwright-report/` and `e2e/test-results/`.
- Given a PR, then CI shows `checks` and `e2e` jobs that run only `bin/dev` commands and need no secrets.

## Dependencies
- F002 (connections), F004 (questions), F005 (chart spec), F006 (save to dashboard): the journeys exercise them.
- Foundations Part B: LLM provider (fake row), Sample database (fixture row); §6.3 and §10 for `bin/dev e2e` and CI.
- External: GitHub Actions; `mcr.microsoft.com/playwright:v1.66.1-noble`; `@playwright/test` 1.66.1 from npm.

## Technical Approach
- Fake provider: `modules/llm/_fake.py`, chosen in `_chain.get_chain()` like the other adapters; `LLMProviderName` gains `"fake"`; a `model_validator` in `core/config.py` enforces FR-4. Patterns: `_groq.py`/`_gemini.py` for the adapter shape, `tests/unit/test_llm.py` and `tests/unit/test_config.py` for tests, `tests/api/test_questions.py` for the api test (observed conventions, [architecture](../../docs/architecture.md)).
- Fixture: generated by hand (synthetic), values chosen so the FR-2 result is easy to assert (three product types with distinct totals).
- `bin/dev e2e`: a separate `compose_e2e()` helper with `-p ai-sql-bi-builder-e2e -f compose.yaml -f compose.override.yaml -f compose.e2e.yaml` and env overrides; `trap` for teardown. `compose.yaml` fixes `name:`, and `-p` overrides it.
- `compose.e2e.yaml`: overrides `api` env (`APP_ENV`, `LLM_*`), `proxy` port, and adds the `e2e` service with `depends_on: proxy: service_healthy`, a `profiles: [e2e]` guard so it never starts in the dev stack by accident, and volume `e2e_node_modules`.
- Playwright config: `baseURL` from `E2E_BASE_URL` (default `http://proxy`), Chromium project only, `retries: 1` in CI and 0 locally, `trace: 'retain-on-failure'`, HTML report `open: 'never'`. Locators by role and label (the UI already uses labels and `aria-label`s), not CSS.
- `e2e/` is not a `bin/dev lint`/`typecheck` target (owner decision 2026-12-19: frontend-layer checks live in the Claude post-edit hooks; Playwright runs in CI on PRs and `main`).
- `.gitignore`: `e2e/node_modules/`, `e2e/playwright-report/`, `e2e/test-results/`.

## Data and API Impact
- No migration, no new route, no API contract change. `LLM_PROVIDER` accepts a new value. New compose project and volumes only for e2e (throwaway).

## Testing and Verification
- api: unit tests for the fake (every canned answer passes `SqlAnswer`, chart check and SQL guard; unknown question; case and whitespace matching), settings guard per `APP_ENV`, `get_chain()` with `fake` builds no fallback; one api test asking through `/api` with `LLM_PROVIDER=fake`.
- Seed: start a fresh sampledb without `sampledb.csv` in the e2e project and check the log line and row count (covered by `bin/dev e2e` itself).
- e2e: the three journeys via `bin/dev e2e`, run twice in a row to show teardown leaves nothing behind.
- Commands: `bin/dev lint`, `bin/dev typecheck`, `bin/dev test`, `bin/dev e2e`. CI itself is verified on the PR's first run.

## Risks and Open Questions
1. Resolved 2026-12-19: no `e2e` lint/typecheck target; e2e runs in CI on PRs and pushes to `main`.
2. F007 (uncommitted, in its own worktree) changes the dashboard page. Journey 3 asserts only the tile title and result, so it should survive F007; if not, F007 updates the journey.
3. The api healthcheck does not cover migrations, so FR-6 runs `alembic upgrade head` explicitly before tests.
4. GitHub runners' Docker builds both images on every run (no layer cache). Acceptable for now; a cache can come later.
