# F001: Sample Database

## Status
done. Evidence: [F001](../evidence/F001/README.md)

## Source
Milestone M1 in [`../product.md`](../product.md) (MVP: demos use public sample data loaded into Postgres).

## Objective
A separate, read-only demo Postgres database, so every later M1 feature can be built and shown without client data.

## Scope
- Included: the `sampledb` service, table, seed, read-only role, and a reseed command.
- Excluded: connecting to it from the app (F002); other datasets.

## Requirements
- FR-1: `bin/dev up` starts `sampledb` and waits until it is healthy. No host port is published.
- FR-2: On first start it creates `supply_chain_products` and loads `infra/sampledb/sampledb.csv` into it.
- FR-3: Column names are `snake_case` and types are real (`integer`, `numeric`, `text`, `date`). `sku` is the primary key.
- FR-4: Every column has a comment. Category columns list their values in the comment. The `order_date` comment says the dates are made up.
- FR-5: Role `sample_reader` can log in and only `SELECT`.
- FR-6: If the CSV is missing, the service still starts with an empty table, and its log says how to get the file and reseed.
- FR-7: `bin/dev reset-sampledb` asks for confirmation, recreates only the sample volume and reseeds it.

## Business Rules and Constraints
- The CSV stays out of git while its license is unconfirmed.
- Capability: foundations Part B, "Sample database for demos".

## Acceptance Criteria
- Given the CSV is present and the volume is new, when `bin/dev up` finishes, then the table has 100 rows with `order_date` from 2025-12-01 to 2026-11-30.
- Given a fresh clone without the CSV, when `bin/dev up` runs, then the whole stack is healthy and the log explains the empty table.
- Given `sample_reader`, when it runs `INSERT`, `UPDATE`, `DELETE` or `CREATE TABLE`, then Postgres denies it.
- Given `bin/dev reset-sampledb`, when the user does not confirm, then nothing changes; when they confirm, the app database is untouched.

## Dependencies
- F000.
- The CSV, which each developer obtains by following `infra/sampledb/README.md`.

## Technical Approach
- **Move `add-order-date.sh` to `infra/sampledb/tools/` and update the README.** The Postgres image runs every top-level `*.sh` in `/docker-entrypoint-initdb.d`, so in its current place the script would run without arguments and abort the first start. Subfolders are ignored.
- Seed with one init shell script, because the role password comes from `SAMPLEDB_READER_PASSWORD`. Pass it as a `psql` variable, not by string concatenation.
- Give the service only the variables it needs through `environment`, not the whole `.env`.
- The source has both "Lead times" and "Lead time". Keep both (`lead_times`, `lead_time`) and say in the comments that the source does not define the difference.

## Data and API Impact
- New volume `sampledb_data`. New variables `SAMPLEDB_PASSWORD` and `SAMPLEDB_READER_PASSWORD` in `.env.example`.
- `reset-sampledb` is destructive for the sample volume only.

## Testing and Verification
- Run the acceptance criteria against the running stack, with and without the CSV.
- `docker compose ps` shows every service healthy and no port for `sampledb`.

## Risks and Open Questions
- If the first start fails halfway, the volume remains half-built and later starts skip the seed. The log and README point to `reset-sampledb`.
- Existing `.env` files need the two new variables; the README says so.
