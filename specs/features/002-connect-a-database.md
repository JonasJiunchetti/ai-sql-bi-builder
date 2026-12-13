# F002: Connect a Database

## Status
done. Evidence: [F002](../evidence/F002/README.md)

## Source
Milestone M1 in [`../product.md`](../product.md) ("a user connects a read-only Postgres database").

## Objective
A user adds a Postgres database in the browser, checks that it works and sees its tables. This feature also builds the app shell the rest of M1 uses.

## Scope
- Included: app shell (layout, navigation, routing); add, test, list and delete connections; one-click sample connection; schema view.
- Excluded: editing a connection (delete and add again), other database engines, SSH tunnels, client certificates, login.

## Requirements
- FR-1: The form takes name, host, port (default 5432), database, user, password, TLS mode (`disable`, `prefer`, `require`; default `prefer`) and "This is sample data" (default off).
- FR-2: The form tells the user to use a read-only database role, and explains that marking a connection as sample data allows its schema to be sent to free AI services.
- FR-3: "Test connection" tries the details without saving them. Saving runs the same test and stores nothing if it fails.
- FR-4: "Add sample database" creates the `sampledb` connection, marked as sample data, without typing credentials.
- FR-5: The list shows name, host, database and the sample mark. Deleting asks for confirmation.
- FR-6: Opening a connection shows its tables and views with columns, types, comments and keys, limited to what its role can read. System schemas are hidden.

## Business Rules and Constraints
- Connection names are unique.
- Passwords are encrypted at rest and never returned or logged.
- The app's own database is rejected as a connection.
- Deleting a connection never touches the target database.
- Capabilities: foundations Part B, "User database connections" and "Web app shell".

## Acceptance Criteria
- Given the running stack, when the user clicks "Add sample database", then it appears in the list and opens to `supply_chain_products` with its columns and comments.
- Given the sample connection already exists, when the user looks for "Add sample database", then it is not offered again.
- Given a wrong password, unknown host or unreachable port, when the user tests or saves, then a specific message appears within 10 seconds and nothing is saved.
- Given a saved connection, when any endpoint returns it, then the response has no password; and the stored value is not the plain password.
- Given `CONNECTION_ENCRYPTION_KEY` is empty, when the stack starts, then it is healthy, and saving a connection explains how to create the key.
- Given the key changed after saving, when the connection is used, then the user is told to delete it and add it again.
- Given a database whose role can read no tables, when it is opened, then the view says so.

## Dependencies
- F001, for the sample connection.

## Technical Approach
- Module `connections`. Shared API conventions are in [architecture](../../docs/architecture.md).
- Web: routes `/connections` and `/connections/:id`. Extend `shared/api/client.ts` with write methods and the error body. Move the health status into the shell.
- Introspection reads the Postgres catalogs in a `READ ONLY` transaction with a timeout.
- Errors shown to the user are mapped to known messages, not raw driver text.

## Data and API Impact
- Migration `0002`: `connections` table. Additive.
- `GET /api/connections`, `POST /api/connections`, `POST /api/connections/test`, `POST /api/connections/sample`, `DELETE /api/connections/{id}`, `GET /api/connections/{id}/schema`.
- New variable `CONNECTION_ENCRYPTION_KEY`, with its generate command in `.env.example`. The api also reads `SAMPLEDB_READER_PASSWORD`.

## Testing and Verification
- Unit: encryption round trip, wrong key, error mapping.
- API: create, duplicate name, failed test, delete, no password in any response or log, introspection with a limited role.
- Web: form validation, error display, empty list, delete confirmation.
- `bin/dev test`, `bin/dev lint`, `bin/dev typecheck`, and a check in the browser at `http://localhost:8080`.

## Risks and Open Questions
- "Sample data" is the user's own declaration; the app cannot verify it. Accepted for a local single-user tool.
- `localhost` in the form means the api container, not the user's machine. The error message must say so. Reaching a database on the host itself may need a compose change, which is not planned.
- TLS mode `require` encrypts but does not verify the server's certificate. Revisit before connecting client databases over the internet.
