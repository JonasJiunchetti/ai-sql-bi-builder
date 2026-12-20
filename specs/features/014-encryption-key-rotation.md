# F014: Encryption Key Rotation

## Status
proposed

## Source
Milestone M4 in [`../product.md`](../product.md) and its brief [`../briefs/M4-admin-managed-settings.md`](../briefs/M4-admin-managed-settings.md) ("Encryption"); foundations Part B, "Encryption key list and rotation".

## Objective
The person who runs the app can protect every stored secret (connection passwords now, secret settings from F015) with one list of keys, and replace a key without losing what was stored, so M4 can keep API keys in the database.

## Scope
- Included: `ENCRYPTION_KEYS` (newest first) used for every stored secret; `CONNECTION_ENCRYPTION_KEY` still read while set; a `generate-key` command; a `rotate-keys` command that re-encrypts every stored secret with the first key; `.env.example` and README updates.
- Excluded: storing settings (F015); external secret managers or a KMS (brief, out of scope); rotating keys from the UI.

## Requirements
- FR-1: The api reads `ENCRYPTION_KEYS` as a comma-separated list of Fernet keys. The first key encrypts; every key can decrypt.
- FR-2: While `CONNECTION_ENCRYPTION_KEY` is set, it is added at the end of the list as a decryption key. If `ENCRYPTION_KEYS` is empty and `CONNECTION_ENCRYPTION_KEY` is set, that key also encrypts, so an existing `.env` keeps working unchanged.
- FR-3: `bin/dev uv run --no-sync python -m bibuilder.cli generate-key` prints a new key and nothing else.
- FR-4: `bin/dev uv run --no-sync python -m bibuilder.cli rotate-keys` re-encrypts every connection password (and, once F015 exists, every secret setting) with the first key, in one transaction, and prints how many values it changed. A value no key can read stops the command, names the connection or setting key (never a value) and changes nothing.
- FR-5: `.env.example` and the README describe the variable, the generate command and the rotation order: put the new key first, restart, run `rotate-keys`, then remove the old key.

## Business Rules and Constraints
- Encryption lives in `core/crypto.py`, used by `connections` (and `settings` in F015). `core` imports no module (foundations §10).
- With no usable key, the app starts, and saving a connection gives the existing 503 `encryption_key_missing`; an invalid key gives `encryption_key_invalid`, naming the variable, never its value.
- A password no listed key can decrypt gives the existing 409 `password_unreadable`.
- Keys are never logged, printed (except by `generate-key`) or returned by the API.

## Acceptance Criteria
- Given only `CONNECTION_ENCRYPTION_KEY` set as today, when the app starts, then existing connections open and new ones can be saved.
- Given connections saved with key A, when `ENCRYPTION_KEYS=B,A`, then they still open, and a new connection is saved with B.
- Given `ENCRYPTION_KEYS=B,A`, when `rotate-keys` runs, then it reports the count, and after removing A every connection still opens.
- Given a password saved with a key no longer listed, when `rotate-keys` runs, then it stops with the connection's name and nothing is changed.
- Given an invalid key in the list, when a connection is saved, then the API answers `encryption_key_invalid` without the key in the body or logs.
- Given no key at all, when a connection is saved, then the API answers `encryption_key_missing`.

## Dependencies
- F002: connection passwords are the values encrypted today.
- Foundations Part B: "Encryption key list and rotation" (`cryptography` MultiFernet, decision 42).

## Technical Approach
- Move `modules/connections/_crypto.py` to `core/crypto.py` with a `MultiFernet` built from the settings; `connections` keeps its error messages.
- `Settings` gains `encryption_keys` (`SecretStr`), parsed into a list.
- Two new subcommands in `bibuilder/cli.py`, following `create_admin`.
- CI: `bin/dev ci-env` writes `ENCRYPTION_KEYS` instead of `CONNECTION_ENCRYPTION_KEY`.

## Data and API Impact
- No schema change. `rotate-keys` rewrites encrypted columns in place, in one transaction.
- No API change.

## Testing and Verification
- Unit: key list parsing, the fallback to `CONNECTION_ENCRYPTION_KEY`, encrypt with the first key and decrypt with any, rotation of a token.
- API/CLI: `rotate-keys` against the test database, including the unreadable case rolling back.
- Existing connection tests pass unchanged. `bin/dev lint`, `bin/dev typecheck`, `bin/dev test`, `bin/dev e2e`.

## Risks and Open Questions
- Losing every key loses every stored secret. The README says to back up `ENCRYPTION_KEYS` with the database backup.
