# M4 brief: admin-managed settings

Source brief for milestone M4 in [product.md](../product.md), kept as the owner wrote it (2026-12-20). `/plan-dev M4` turns it into feature specifications; it is not a spec itself.

## Points to settle when planning M4

The brief was written generically. These points differ from the current repo and [foundations](../../docs/foundations.md), and are decided at `/plan-foundations` and `/plan-dev M4`, not here:

- **Locked core change.** Foundations §9 says local secrets live in `.env` only, and the LLM block (Part B) keeps LLM keys only in `.env`. Moving LLM keys into the database changes locked items and needs `/plan-foundations` and owner approval.
- **Paths and commands.** The brief's `backend/app/...`, `APP_DB_URL` and `python -m app.cli` map to `apps/api/src/bibuilder/...`, the existing database settings and a `bin/dev` command (§6.3: everything runs through `bin/dev` inside containers).
- **Encryption key.** User database passwords are already encrypted with Fernet and `CONNECTION_ENCRYPTION_KEY`. Decide whether `SETTINGS_ENCRYPTION_KEY` is a second key or one MultiFernet key list serves both.
- **Target database connection.** User database connections already live in the app database, managed by admins (M1, M3). See the M4 open question in product.md.
- **Embeddings.** The app has no embedding model or vector store today, so the "Embeddings" group may have nothing to hold yet.
- **Fake provider.** `LLM_PROVIDER=fake` is allowed only when `APP_ENV` is `local`, `test` or `ci` (decision 36). The same guard must hold when the provider comes from the database.
- **Free-tier rule.** `LLM_TIER` drives the free-tier data rule (decision 25); it moves with the other LLM settings and keeps that rule.
- **Admin role.** "Admin-only" uses the M3 admin role and sessions (decision 39).

---

# Task: Move runtime config from .env into the database (admin-managed settings)

## Goal
Let the client manage their own settings (LLM provider, model, API keys, the
target database connection) from an admin screen, with no redeploy and no
.env editing. After this, .env holds only bootstrap values.

## Before coding
1. Inspect how config is loaded today (pydantic-settings? os.environ?) and
   list every setting currently read from .env.
2. Sort each one into:
   - BOOTSTRAP: stays in .env (needed before the DB is reachable, or
     infrastructure-level): APP_DB_URL, SETTINGS_ENCRYPTION_KEY, APP_ENV,
     CORS origins, etc.
   - RUNTIME: moves to the DB (LLM provider, model, API keys, embedding
     model, target DB connection, row limit, query timeout, etc.)
3. Show me the classification and the plan before implementing.

## Data model (Alembic migration)
Table `settings`:
- key (str, PK), e.g. "llm.provider", "llm.api_key", "target_db.url"
- value (text): plaintext for normal values, ciphertext for secrets
- is_secret (bool)
- updated_at, updated_by

Table `settings_audit`:
- id, key, action (created/updated/deleted), changed_by, changed_at
- Never store values (old or new) in the audit table.

## Encryption
- Use `cryptography.fernet.Fernet` with SETTINGS_ENCRYPTION_KEY from .env.
- Encrypt every value where is_secret=true before writing. Decrypt only
  inside the backend when the value is used.
- Support key rotation with MultiFernet (list of keys, first one encrypts).
- Add a CLI command to generate a key and one to re-encrypt all secrets
  with the newest key.

## Settings service (backend/app/core/settings_service.py or similar)
- `get(key)`, `get_secret(key)`, `set(key, value, user)`, `delete(key, user)`
- Typed access through a Pydantic model (RuntimeSettings) so the rest of
  the code never reads raw strings.
- In-memory cache with invalidation on write. With multiple workers, also
  use a short TTL (e.g. 30s) or a version column checked per request.
- Fallback order: DB value, then .env value (migration period only), then
  default. Log a warning when a value comes from the .env fallback.

## Provider wiring
- The LLM client and the target-DB engine are built from RuntimeSettings,
  not at import time. Rebuild them when the settings version changes.
- The target DB connection must be checked as read-only where possible.
  Enforce a statement timeout and a max row limit from settings.

## API (admin-only, behind auth)
- GET /api/admin/settings: all settings; secrets masked (e.g. "sk-...a3f9")
- PUT /api/admin/settings/{key}: update; secrets are write-only and never
  returned in full
- POST /api/admin/settings/test: validate candidate values without saving
  (tiny LLM call; `SELECT 1` on the target DB) and return ok/error
- Saving runs the same test first and rejects invalid values.

## Frontend (React)
- Admin "Settings" page grouped as LLM / Embeddings / Data source / Limits.
- Secret fields show only the masked value, with a "Replace" action.
- "Test connection" button per group, with success/error feedback.

## Migration from .env
- One-off command `python -m app.cli import-env-settings`: copies RUNTIME
  values from .env into the DB (encrypting secrets) and skips keys that
  already exist.
- Update .env.example to bootstrap values only, and update the README.

## Security
- Never log secret values (add a log filter/redaction test).
- Secrets never appear in API responses, error messages or the audit log.
- Only admin users can call the settings endpoints.

## Tests
- Encrypt/decrypt round trip; MultiFernet rotation
- Masking in API responses
- Cache invalidation after update
- Fallback order (DB > .env > default)
- Non-admins get 403
- Test endpoint with a valid and an invalid key (LLM call mocked)

## Done when
- The app starts with only bootstrap values in .env.
- Changing the API key or model in the UI takes effect without a restart.
- A wrong key is rejected at save time with a clear message.
- No secret appears in logs, responses or the audit table.

## Out of scope (later tasks)
- Re-indexing the vector store when the embedding model changes
- Multi-tenancy
- External secret managers (Vault, cloud KMS)
