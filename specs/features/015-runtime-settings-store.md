# F015: Runtime Settings Store

## Status
proposed

## Source
Milestone M4 in [`../product.md`](../product.md) and its brief [`../briefs/M4-admin-managed-settings.md`](../briefs/M4-admin-managed-settings.md) ("Data model", "Settings service", "Provider wiring", "Migration from .env"); foundations Part B, "Runtime settings".

## Objective
The app reads its AI settings and query limits from the app database, falling back to `.env`, and picks up a change on the next request without a restart, so F016 can let an admin change them.

## Scope
- Included: the `settings` and `settings_audit` tables and a version counter; the settings service (`get`, `set`, `delete`) with typed `RuntimeSettings`; the read order database, `.env`, default; the process cache checked against the version counter; the LLM provider chain and the query limits built from `RuntimeSettings`; secrets encrypted with F014; a log filter that masks secret values; the `import-env-settings` command; `.env.example` and README updates.
- Excluded: the admin routes and page, validation before save and masks in responses (F016); embeddings (none exist); session lifetimes, which stay in `.env` (owner decision); a default connection (owner decision: none).

## Requirements
- FR-1: Runtime keys: `llm.provider`, `llm.fallback_provider`, `llm.tier`, `llm.groq.api_key`, `llm.groq.model`, `llm.gemini.api_key`, `llm.gemini.model`, `query.timeout_ms`, `query.row_limit`. Each maps to its `.env` variable from foundations. The two API keys are secret.
- FR-2: Reading a key returns the database value if one is stored, else the `.env` value, else the code default. A value that comes from `.env` logs one warning per key per process, naming the key, never the value.
- FR-3: `RuntimeSettings` is the only way other modules read these values; it is a Pydantic model validated on load (types, allowed providers, limit bounds of foundations constraint 10).
- FR-4: `set` and `delete` write the row, an audit row (`created`, `updated` or `deleted`, the admin, the time; never a value) and bump the version counter in one transaction. `delete` returns the key to its `.env` or default value.
- FR-5: Each request reads the version counter once. When it changed, the api rebuilds `RuntimeSettings` and the LLM provider chain before the request uses them, so a change applies on the next request in every worker.
- FR-6: Secret values are stored encrypted (F014) and decrypted only inside the api when used.
- FR-7: `bin/dev uv run --no-sync python -m bibuilder.cli import-env-settings` copies the runtime values set in `.env` into the database, encrypting secrets, skips keys already stored, records an audit row per created key with "import" as the actor, and prints the keys it copied and skipped.
- FR-8: A logging filter masks every current secret value in any log record, from any logger.

## Business Rules and Constraints
- The fake provider is accepted only when `APP_ENV` is `local`, `test` or `ci`, whatever the source (decision 36). A stored `fake` in another environment is ignored with an error log, and the `.env` or default value is used.
- The free-tier rule (LLM block constraint 3) reads `llm.tier` from `RuntimeSettings`; its refusal message no longer says to edit `.env` but to ask an admin to set the tier on the Settings page.
- A stored secret no key can decrypt is treated as missing for that request, with an error log naming the key; the app falls back to `.env` or default and does not fail other requests.
- The `.env` fallback is permanent: an empty settings table behaves exactly like the app before M4.

## Acceptance Criteria
- Given an empty settings table and `.env` as today, when a question is asked, then it behaves as before M4 and a warning names each runtime key read from `.env`.
- Given `query.row_limit` stored as 50 and `QUERY_ROW_LIMIT=1000` in `.env`, when a query runs, then at most 50 rows return.
- Given a stored value, when it is deleted, then the next request uses the `.env` value, and without one, the default.
- Given a running api, when `llm.groq.model` is set through the service, then the next question uses the new model without a restart.
- Given two api processes, when one sets a value, then the other uses it on its next request.
- Given a stored API key, when the database row is read directly, then the value is ciphertext.
- Given a set, update and delete, then `settings_audit` holds three rows with no value in any column.
- Given a log call that includes a stored secret, then the record shows the mask.
- Given `APP_ENV=production` and `llm.provider=fake` stored, then the provider used is the `.env` or default one and an error is logged.
- Given `.env` with keys set and one key already stored, when `import-env-settings` runs, then it copies the others, encrypts the secret ones and reports the skipped key; running it again copies nothing.

## Dependencies
- F014: encryption of secret values.
- F004: the LLM provider chain that is rebuilt from settings.
- F003: the query limits that move to settings.
- F010: the user recorded in `updated_by` and `changed_by`.
- Foundations Part B: "Runtime settings" (decision 41).

## Technical Approach
- New module `modules/settings` (models, service, `RuntimeSettings`, request dependency). It imports `core`, `accounts` (the user type) and `llm` (to build the chain); `llm` does not import `settings`.
- `llm` builds the chain from values that `settings` passes in, and the query code takes values from `RuntimeSettings` instead of `get_settings()` for these keys. `connections`, `dashboards` and `questions` receive `RuntimeSettings` through the dependency; a test fails if they read these keys from `get_settings()`.
- The cache holds `(version, RuntimeSettings, ProviderChain)` per process; a lock prevents two concurrent rebuilds.
- The log filter is installed in `core` at startup; `settings` gives it the current secret values after each rebuild.
- See [architecture](../../docs/architecture.md), "Runtime settings (Proposed (M4))".

## Data and API Impact
- Migration: `settings` (`key` text PK, `value` text, `is_secret` bool, `updated_at`, `updated_by` FK to users, set null on delete), `settings_audit` (`id`, `key`, `action`, `changed_by` FK set null, `changed_at`), `settings_version` (one row, integer). Additive only.
- No API route (F016).

## Testing and Verification
- Unit: read order, `RuntimeSettings` validation, fake guard by source, log masking.
- API: cache invalidation after a write (same process and a second app instance on the same database), row limit and model changes taking effect, audit rows without values, ciphertext at rest, unreadable secret falling back.
- CLI: `import-env-settings` copy, skip and rerun.
- e2e: unchanged journeys pass with an empty settings table. `bin/dev lint`, `bin/dev typecheck`, `bin/dev test`, `bin/dev e2e`.

## Risks and Open Questions
- One extra select per request. Accepted: the counter is a single-row table; measure only if a request budget appears.
