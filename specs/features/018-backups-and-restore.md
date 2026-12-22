# F018: Backups and Restore

## Status
proposed

## Source
- Small feature: "nightly backups of the production database outside the server, and a tested way back." Foundations change of 2026-12-21 ([foundations](../../docs/foundations.md) §6.4).

## Objective
If the server or its data is lost, the owner can bring back users, connections, dashboards and settings from at most about one day before.

## Scope
- Included: upload to OCI Object Storage; the nightly timer; cleanup of old local dumps; `bin/prod restore`; backup state in `bin/prod status`; bucket setup and recovery steps in `docs/deploy.md`.
- Excluded: point-in-time recovery; backup of `sampledb`; email or chat alerts; copies in a second region; creating the bucket (the owner does it in the OCI console).

## Requirements
- FR-1 (upload): `bin/prod backup` uploads the dump after writing it. If the upload fails, the local dump stays and the command fails.
- FR-2: Without an upload URL, the backup stays local and the command says so. A backup made by `deploy` does not block the deploy when only its upload fails; it warns.
- FR-3 (schedule): a systemd timer runs the backup every night, and after start-up if the server was off at that time.
- FR-4 (cleanup): local dumps older than 7 days are deleted only after a new dump succeeds. The newest dump is always kept.
- FR-5 (state): `bin/prod status` shows the last local dump, the last successful upload and the upload URL's end date. It warns when the last upload is over 26 hours old or the URL ends within 30 days.
- FR-6 (restore): `bin/prod restore <file>` checks the file, asks the owner to type the database name, and backs up the current data. It then loads the file into a new database and swaps it in only if the load succeeds. The replaced database is kept until the next restore.
- FR-7: After a restore, migrations bring the data to the running version. If the file is from a newer version, restore stops before changing anything and says so.
- FR-8: The upload URL never appears in output, logs or the process list.

## Business Rules and Constraints
- The server can write to the bucket but not read or list it. To recover, the owner downloads the file from the OCI console.
- The bucket is private and keeps dumps for 30 days through a rule the owner creates.
- A dump holds names, emails and password hashes. Connection passwords and AI keys inside it stay encrypted, and `ENCRYPTION_KEYS` is never stored with it.

## Acceptance Criteria
- Given a configured bucket, when the nightly run ends, then a new dated file is in the bucket and `status` shows the upload time.
- Given an expired upload URL, when a backup runs, then the local dump exists, the command fails, and `status` shows the warning.
- Given a restore of last night's file, when it ends, then users can sign in, dashboards open, and a saved connection still works with the same encryption key.
- Given a damaged file, when it is restored, then the current data is unchanged and the app keeps running.
- Given a wrong answer to the confirmation, then nothing changes.
- Given a new server with the same `.env`, when the owner deploys and restores a downloaded file, then the app works as before.

## Dependencies
- F017: `bin/prod`, the production stack and the local dump.
- External: an OCI Object Storage bucket and a write-only pre-authenticated URL, created by the owner.

## Technical Approach
Proposed.
- Dumps use `pg_dump` custom format from inside the `db` container, so versions always match. `pg_restore --list` checks a file before use.
- The upload uses a pinned `curlimages/curl` container (arm64 available); the URL is passed on standard input (FR-8).
- systemd unit files live in `infra/systemd/`; `docs/deploy.md` has the commands to install them.
- `deploy`, `backup` and `restore` share a lock, so two never run at once.

## Data and API Impact
- No migration and no API change.
- **Destructive:** restore replaces the production database, protected by the confirmation, the backup and the kept copy of FR-6. Cleanup deletes only dumps that `bin/prod` made.

## Testing and Verification
- CI, on the production stack with a small local upload target: backup, change data, restore, data is back; damaged file; failed upload; cleanup keeps the newest dump.
- On the server: one real upload, one timer run, and one restore of a file downloaded from the bucket, before the app is used for real work.

## Risks and Open Questions
1. The upload URL has an end date. An expired one shows only in `status` and in the timer's failed state, because there are no alerts.
2. Someone who gets the write-only URL could overwrite existing files. The guide must include a bucket setting that prevents this; which one works together with the 30-day rule is checked during implementation.
3. Open: the bucket and its URL. Needed on the server, not for the implementation.
