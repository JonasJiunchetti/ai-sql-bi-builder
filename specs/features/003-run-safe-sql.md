# F003: Run Safe SQL

## Status
done. Evidence: [F003](../evidence/F003/README.md)

## Source
Milestone M1 in [`../product.md`](../product.md) ("sees the SQL, a result table") and its risk "Generated SQL is wrong but looks plausible".

## Objective
A user runs a read-only query on a connected database and sees the result as a table. The same path later runs AI-generated SQL, so its safety is proven before any AI is involved.

## Scope
- Included: SQL guard, read-only executor, SQL editor, result table.
- Excluded: saving queries, export, autocomplete, several statements at once.

## Requirements
- FR-1: On a connection's page the user writes SQL and runs it.
- FR-2: Only one `SELECT` is accepted (including `WITH` and set operations). Anything else is rejected with the reason, before reaching the database.
- FR-3: Results are capped at `QUERY_ROW_LIMIT`. A larger limit in the SQL is lowered to the cap, and a smaller one is kept.
- FR-4: When rows were cut, the page says the result is incomplete.
- FR-5: A query over `QUERY_TIMEOUT_MS` is cancelled and the user is told.
- FR-6: The table shows column names, aligns numbers right, distinguishes `NULL` from empty text, and can be sorted and scrolled.
- FR-7: Database errors, such as an unknown column, show Postgres's message and keep the SQL in the editor.

## Business Rules and Constraints
- No query reaches a user database without passing the guard, including hand-written SQL.
- Sorting applies only to the rows shown. When the result was cut, the page must not suggest otherwise.
- Capabilities: foundations Part B, "SQL guard" and "User database connections".

## Acceptance Criteria
- Given the sample connection, when the user runs `SELECT product_type, sum(revenue_generated) FROM supply_chain_products GROUP BY 1`, then three rows appear.
- Given `INSERT`, `DROP`, `COPY`, `SET`, two statements, a data-modifying CTE, `SELECT ... INTO`, `FOR UPDATE` or a denied function, when it is run, then it is rejected with a reason and the database receives nothing.
- Given a write that somehow passes the guard, when the executor runs it, then the read-only transaction refuses it.
- Given more rows than the cap, when the query runs, then exactly the cap is shown with the notice; with exactly the cap, there is no notice.
- Given a query that returns no rows, when it finishes, then the column names and "No rows" appear.
- Given SQL containing `%` or two columns with the same name, when it runs, then the result is correct.

## Dependencies
- F002.

## Technical Approach
- Module `sqlguard` returns a guarded-query type, the only input the executor in `connections` accepts ([architecture](../../docs/architecture.md)).
- Fetch one row more than the cap to know whether the result was cut.
- The deny-list must also cover functions that run SQL from text (`query_to_xml` and relatives), change settings (`set_config`), act on other sessions (`pg_terminate_backend`, `pg_cancel_backend`), take advisory locks, or read server files. Check names with and without the `pg_catalog.` prefix.
- The editor is a plain text area in M1.

## Data and API Impact
- `POST /api/connections/{id}/query` with `{"sql"}`, returning the shared result shape plus the SQL that actually ran.
- New variables `QUERY_TIMEOUT_MS` and `QUERY_ROW_LIMIT`.

## Testing and Verification
- Unit: a table of accepted and rejected SQL, including comments, odd casing, quoted names, nested CTEs and `LIMIT ALL`.
- Integration: timeout, cap boundaries, value types (large numbers, `numeric`, dates, `NULL`, arrays, JSON), and the read-only layer tested with the guard bypassed.
- Web: cut-result notice, rejection message, empty result.
- `bin/dev test`, `bin/dev lint`, `bin/dev typecheck`. Finish with `/security-review`.

## Risks and Open Questions
- A deny-list cannot name functions a client wrote. The read-only role and transaction are the protection there.
- sqlglot may reject valid but unusual Postgres syntax. Accepted: rejecting is the safe failure.
- The cap limits rows, not bytes, so very wide values could still be slow.
