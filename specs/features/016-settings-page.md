# F016: Settings Page

## Status
proposed

## Source
Milestone M4 in [`../product.md`](../product.md) and its brief [`../briefs/M4-admin-managed-settings.md`](../briefs/M4-admin-managed-settings.md) ("API", "Frontend", "Security", "Done when").

## Objective
An admin sees and changes the AI settings and query limits on a Settings page, tests them before saving, and a wrong value is refused at save time with a clear message, without a redeploy or editing `.env`.

## Scope
- Included: admin-only routes `GET`, `PUT`, `DELETE /api/admin/settings/...` and `POST /api/admin/settings/test`; validation before save; masked secrets; a Settings page with the groups "AI models" and "Query limits"; "Test" per group; "Replace" for secrets; "Reset" to the `.env` or default value; showing where each value comes from.
- Excluded: storing and reading settings (F015); keys and rotation (F014); an "Embeddings" or "Data source" connection group (owner decision: no new connection; embeddings do not exist); a view of the audit log (rows are written by F015; a viewer is a later request).

## Requirements
- FR-1: `GET /api/admin/settings` lists every runtime key with its value, its source (`database`, `env` or `default`) and, for secrets, only `is_set` and a mask (first 4 and last 4 characters, e.g. `gsk_...a3f9`; values under 12 characters show only `...`).
- FR-2: `PUT /api/admin/settings/{key}` validates and saves one value. Secrets are write-only: the response never contains the value.
- FR-3: `POST /api/admin/settings/test` takes candidate values for one group and checks them without saving: for "AI models", one minimal call to each configured provider with its candidate key and model (none with the fake provider); for "Query limits", the bounds. It answers ok or a clear error per provider.
- FR-4: `PUT` runs the same check first and saves nothing when it fails, answering 422 with the reason (for example "Groq refused the key" or "model not found"), never the key.
- FR-5: `DELETE /api/admin/settings/{key}` resets the key to its `.env` or default value.
- FR-6: The Settings page (admin only, in the admin navigation next to Users) shows each group with each value and its source. Secrets show the mask and a "Replace" action; the new value is typed in a password field and never shown again.
- FR-7: Each group has "Test" (FR-3) and shows success or the error next to the group; "Save" shows the FR-4 error the same way.
- FR-8: Choosing `paid` for the tier explains the free-tier rule (only sample data while free) before saving.

## Business Rules and Constraints
- Every route needs the admin role (decision 39); builders and viewers get 403, signed-out users 401.
- `fake` is offered and accepted only when `APP_ENV` is `local`, `test` or `ci`.
- The provider check sends no schema, question or company data: a fixed prompt only (free-tier rule).
- Secrets never appear in responses, error bodies, logs or the audit table (F015 masks logs).
- A change applies from the next request (F015).

## Acceptance Criteria
- Given an admin, when they open Settings, then they see both groups, each value with its source, and secrets only masked.
- Given an admin, when they replace the Groq key with a key the provider refuses, then saving fails with a clear message, the old key stays in use, and the response does not contain the new key.
- Given a valid new Groq key (provider mocked in tests), when saved, then the next question uses it without a restart, and the page shows the new mask with source `database`.
- Given an admin, when they set the row limit to 20 and run a query, then at most 20 rows return; when they reset it, the `.env` value applies again.
- Given a row limit of 0 or above 100,000, then saving is refused with the allowed range.
- Given "Test" on "AI models" with candidate values, then nothing is saved whatever the result.
- Given a builder or viewer, when they call any `/api/admin/settings` route, then the API returns 403, and the page is not in their navigation.
- Given `APP_ENV=production`, then `fake` is not offered and `PUT` refuses it.

## Dependencies
- F015: storage, read order, cache and audit.
- F012: the admin role and navigation.
- F004: the providers used by the check.

## Technical Approach
- `modules/settings` gains the admin router (`/api/admin/settings`), mounted in `create_app()` with the other signed-in routers; the check uses the `LLMProvider` interface with a small fixed prompt, through a new `llm` function for a connectivity check.
- Web: `features/settings/` (page, group cards, replace dialog, test results), following `features/users/`.
- Error codes: `setting_unknown` (404), `setting_invalid` (422), `provider_check_failed` (422).

## Data and API Impact
- Routes above. No schema change beyond F015.

## Testing and Verification
- API: every acceptance criterion, with the provider calls mocked; a test that no response or log contains a secret; the route-role test lists the new routes as admin.
- Web: masks, replace dialog, test and save feedback, tier warning, hidden for non-admins.
- e2e: an admin opens Settings, sets the row limit, runs a query that is cut at that limit, then resets it. Key validation stays in API tests (CI has no provider keys).
- `bin/dev lint`, `bin/dev typecheck`, `bin/dev test`, `bin/dev e2e`.

## Risks and Open Questions
- The provider check spends one request of the free quota per test or save. Accepted.
