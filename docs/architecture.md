# Architecture: shared technical decisions

Decisions that several features share and that [foundations](foundations.md) does not already cover. Stack, containers, network, conventions and capabilities live there and are not repeated here.

Tags: **Observed** (already in the repo), **Proposed** (new in the M1 plan, approved together with it), **Proposed (M2)** (new in the M2 plan, awaiting approval), and likewise **Proposed (M3)** and **Proposed (M4)**.

## Observed conventions

| Area | Convention | Example |
|---|---|---|
| API module | One package per domain. Internals are `_private.py`; the package `__init__` exports the public API. Checked by import-linter. | `apps/api/src/bibuilder/modules/health/` |
| Routers | Each module exports `router`; `create_app()` mounts it under `/api`. | `apps/api/src/bibuilder/main.py` |
| App database | Async SQLAlchemy session through the `get_session` dependency; ORM models extend `Base`. | `apps/api/src/bibuilder/core/db.py` |
| Settings | One `Settings` class, read through `get_settings()`. | `apps/api/src/bibuilder/core/config.py` |
| Logging | Module-level `logging.getLogger(__name__)`. | `modules/health/_router.py` |
| API tests | `client` fixture against a migrated test database; `dependency_overrides` for failures. | `apps/api/tests/conftest.py`, `tests/api/test_health.py` |
| Web feature | `features/<name>/Component.tsx` with a co-located test that stubs `fetch`. | `apps/web/src/features/health/` |
| API calls (web) | Relative `/api` URLs through `shared/api/client.ts`. Only `getJson` exists today. | `apps/web/src/shared/api/client.ts` |

There is no example yet of an ORM model, a write endpoint, an error body, or client-side routing. The proposals below set those patterns.

## Modules (proposed)

| Module (api) | Responsibility | Uses |
|---|---|---|
| `connections` | Stored connections, password encryption, schema introspection, read-only executor | `sqlguard` |
| `sqlguard` | Pure functions: SQL text in, guarded query or rejection out | none |
| `llm` | `LLMProvider` interface, Groq and Gemini adapters, fallback | `charts` (spec schema only) |
| `charts` | Chart spec schema and its validation against result columns | none |
| `questions` | Orchestrates question → SQL → result → chart | all of the above |

```text
question ─▶ questions ─▶ llm ─▶ sqlguard ─▶ connections (read-only executor) ─▶ user database
                                                     │
                              charts (validate spec) ◀┘ ─▶ SQL + table + chart to the browser
```

**The executor accepts only the guarded-query type that `sqlguard` produces, never a string.** This makes "the guard runs on every query" a type rule instead of a habit.

## Data ownership (proposed)

- The app database stores connections only. Questions, SQL and results are not persisted in M1; saving is M2.
- User data is read per request, returned to the browser and never stored or logged.
- **The LLM receives the question and the schema only:** table and column names, types, comments and keys. It never receives rows or column values in M1. Useful category values can be described in column comments, as the sample database does.

## API conventions (proposed)

- **Errors:** `{"detail": {"code": "<snake_case>", "message": "<text for the user>"}}`. Request-validation errors keep FastAPI's default `422` body. The web client reads `code` and `message` into `ApiError`.
- **Result shape:** `{"columns": [{"name", "kind"}], "rows": [[...]], "truncated": bool}`.
  - `kind` is `number`, `text`, `date`, `datetime`, `boolean` or `other`.
  - Rows are arrays, so duplicate column names survive.
  - `bigint` and `numeric` values travel as strings to keep their precision; dates use ISO 8601; SQL `NULL` is `null`.
- **Time budget:** nginx cuts a request at 60 s by default. Each LLM call times out at 20 s, SDK retries are off, and there is at most one fallback. With the 15 s query timeout the worst case is about 55 s.

## Security (proposed)

- M1 has no login. It is safe only because the proxy listens on `127.0.0.1`. **Do not deploy or expose it before authentication exists.**
- Layers for user SQL: read-only database role (asked of the user), guard, `READ ONLY` transaction, `statement_timeout`, row cap.
- Never log passwords, API keys, prompts or result rows. Never give a secret a `VITE_` prefix: Vite would ship it to the browser.

## Testing (proposed)

- Automated tests never call a real LLM: adapters are tested with stubbed SDK responses and `questions` with a fake provider.
- Executor and introspection tests run against the test database in the `db` service, using a read-only role created by a fixture.
- Every feature passes `bin/dev test`, `bin/dev lint` and `bin/dev typecheck`.
- End-to-end journeys (F009) run with `bin/dev e2e` against `LLM_PROVIDER=fake` and the committed sample-data fixture; CI runs lint, typecheck, test and e2e on every PR ([foundations](foundations.md) §10).
- Answer quality is checked by hand with a fixed question set ([F004](../specs/features/004-ask-in-plain-language.md)).

## Dashboards (Proposed (M2))

The data rule above, "the app database stores connections only", becomes "connections and dashboards" with M2. Everything else in it still holds.

| Module (api) | Responsibility | Uses |
|---|---|---|
| `dashboards` | Dashboards, saved charts and their layout; reruns a saved chart (date range, then guard, then executor, then chart check) | `connections`, `sqlguard`, `charts` |
| `sqlguard` (extended) | Also returns the tables a SQL text reads, and adds a date range to the `WHERE` (F008). Still pure functions, and still the only importer of sqlglot. | none |

- **Stored, and never more:** for each chart, its SQL text as written, its chart spec, title, grid position and optional date column. Result rows, and the SQL with the date range added, are never stored or logged.
- **A rerun is a query, not a question.** No AI call, so the free-tier rule (F004) does not apply. Every rerun goes through the guard again.
- **One tile, one request.** The dashboard page loads the structure once. Each tile then calls `POST /api/dashboards/{id}/charts/{chart_id}/run` on its own, so a slow or broken tile does not block the others. The web runs at most 4 at a time. Each request keeps the [time budget](#api-conventions-proposed): one query of at most 15 s.
- **Connection usage hook.** `dashboards` depends on `connections`, so `connections` must not import `dashboards`, because the import-linter layers forbid it. `connections` instead exposes a way to register "who uses this connection" functions. `main.create_app()` registers the `dashboards` one.
  - `DELETE /api/connections/{id}` asks every registered function. If any dashboard uses the connection, the delete is refused with `409 connection_in_use`, listing those dashboards.
  - `?force=true` deletes anyway, and the database cascade (`ON DELETE CASCADE`) removes the dashboards in the same transaction.
- **Error body extension.** An error may carry one extra field named for its code, for example `dashboards` on `connection_in_use`. `ApiError` gains an optional `extra` mapping, and the web `ApiError` keeps the whole `detail` so a page can read it. `code` and `message` stay as they are.
- **Layout data.** Positions sit on a 12-column grid as integers `x, y, w, h`. The api validates them (bounds, no overlap, every chart exactly once). Settings specific to react-grid-layout are never stored (foundations Part B, "Dashboard grid").
- **Date range.** `from` and `to` are whole dates, both included. The added condition is `col >= from AND col < to + 1 day`. Where it cannot be placed safely, the tile runs unfiltered with a note. The rules are in [F008](../specs/features/008-filter-a-dashboard-by-date.md).

## Accounts and access (Proposed (M3))

The data rule becomes "connections, dashboards, users, sessions and shares". The M1 security note "M1 has no login" ends with F010; the app still stays on `127.0.0.1` until a deploy target is chosen.

| Module (api) | Responsibility | Uses |
|---|---|---|
| `accounts` | Users, password hashing, sessions, `current_user` and `require_role` dependencies, the auth and users routers | none |
| `dashboards` (extended) | Owners, shares, "visible to user" queries; receives a leaving user's dashboards | `accounts`, `connections`, `sqlguard`, `charts` |
| `connections`, `questions` (extended) | Declare a minimum role per route | `accounts` |

- **Signed in by default.** `create_app()` adds the session dependency to every router; only `GET /api/health` and `POST /api/auth/login` are open. A test lists every route with its minimum role and fails on any route that declares none.
- **Invisible is not found.** A dashboard a user cannot see answers 404, like one that does not exist, so ids reveal nothing.
- **User-leaving hook.** `dashboards` depends on `accounts`, so `accounts` cannot import it. As with the connection usage hook (M2), `accounts` exposes a register function for "user is leaving" handlers, and `create_app()` registers the `dashboards` one, which moves the dashboards to the receiver the admin chose. The whole delete is one transaction.
- **Error codes added:** `not_signed_in`, `wrong_credentials` (401), `password_change_required`, `forbidden`, `bad_origin` (403), `user_not_found` (404), `email_taken`, `receiver_required`, `not_allowed` (409), `wrong_password`, `same_password`, `invalid_receiver`, `unknown_users` (422), `account_locked` (429).
- **Tests sign in.** API tests get a `client_as(role)` fixture; e2e journeys sign in through `/api/auth/login` with an admin that `bin/dev e2e` creates.

## Runtime settings (Proposed (M4))

Foundations Part B ("Runtime settings", "Encryption key list") holds the locked choices; this section adds how the modules share them. The data rule becomes "connections, dashboards, users, sessions, shares and runtime settings".

| Module (api) | Responsibility | Uses |
|---|---|---|
| `core` (extended) | `crypto.py` (MultiFernet from `ENCRYPTION_KEYS`); the log filter that masks secret values | none |
| `settings` (new) | `settings`, `settings_audit` and version tables; service with the read order database, `.env`, default; `RuntimeSettings` and its request dependency; the admin router | `accounts`, `llm` |
| `llm` (extended) | Builds the provider chain from `RuntimeSettings`; a connectivity check for the Settings page | none |
| `connections`, `dashboards`, `questions` (extended) | Read the query limits and the tier from `RuntimeSettings` | `settings` |

- **One version check per request.** The `RuntimeSettings` dependency reads the single-row version counter; when it changed, it rebuilds the cached `RuntimeSettings` and provider chain under a lock. Writes bump the counter in their own transaction, so every worker sees a change on its next request.
- **Bootstrap stays in `get_settings()`.** Database, `APP_ENV`, encryption keys, sessions and e2e values are read from the environment only; a test fails if a module reads a runtime key through `get_settings()`.
- **Secrets are write-only.** Responses carry a mask and `is_set`; the audit table records key, action, user and time only.
- **Error codes added:** `setting_unknown` (404), `setting_invalid`, `provider_check_failed` (422).

## To validate

- `groq`, `google-genai` and `sqlglot` on Python 3.14: confirmed when they are added. A failure is a foundations change.
- Whether schema alone, without values, gives good enough SQL: measured in F004.
- react-grid-layout on React 19 (foundations gives no explicit statement): confirmed when F006 installs it.
- Whether the safe-placement rule for the date range covers the queries contacts actually save: noted per tile in F008, then reviewed after the first demos.
