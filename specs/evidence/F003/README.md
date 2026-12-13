# F003 evidence

Checked on 2026-12-13 in Chrome at `http://localhost:8080`, against the running stack.

| Criterion | Result | Evidence |
|---|---|---|
| Revenue by product type returns three rows | Pass | [three-rows.jpg](three-rows.jpg) |
| INSERT, DROP, COPY, SET, two statements, data-modifying CTE, SELECT INTO, FOR UPDATE and a denied function are rejected with a reason | Pass | [1 INSERT](rejected-1-insert.png), [2 DROP](rejected-2-drop.png), [3 COPY](rejected-3-copy.png), [4 SET](rejected-4-set.png), [5 two statements](rejected-5-two-statements.png), [6 CTE](rejected-6-data-modifying-cte.png), [7 SELECT INTO](rejected-7-select-into.png), [8 FOR UPDATE](rejected-8-for-update.png), [9 function](rejected-9-denied-function.png) |
| The database receives none of them | Pass. One query ran before the nine and one after; the sample database's statement log has nothing in between | [database-log-between-markers.txt](database-log-between-markers.txt) |
| A write that skips the guard is refused by the read-only transaction | Pass. Automated test only: the app offers no way to skip the guard | [automated-tests.txt](automated-tests.txt) |
| More rows than the cap: exactly 1,000 rows and a notice | Pass. 1,000 table rows counted in the page for a 1,001-row query | [result-cut.jpg](result-cut.jpg) |
| Exactly the cap: no notice | Pass | [exactly-the-cap.jpg](exactly-the-cap.jpg) |
| No rows: column names and "No rows" | Pass | [no-rows.jpg](no-rows.jpg) |
| `%` and repeated column names | Pass. The same query shows NULL apart from empty text, and a number above 2^53 intact | [percent-and-repeated-names.jpg](percent-and-repeated-names.jpg) |

Also seen: a slow query cancelled at 15 s ([timeout.jpg](timeout.jpg)), a database error with the SQL kept
([database-error.jpg](database-error.jpg)) and sorting by a column ([sorted-by-price.jpg](sorted-by-price.jpg)).

The wording of the cut notice was shortened after `result-cut.jpg` was taken: its second sentence is now
"Sorting orders only these rows."

Logging every statement was turned on for the sample role during this check only, and turned off afterwards.

## Security review

No high or medium finding. One function was added to the deny-list as a result: `invoke`, which calls AWS
Lambda on Amazon RDS. The deny-list cannot know functions that a client wrote, so the read-only database role
is still the main protection.
