import logging
import re
from dataclasses import dataclass
from itertools import pairwise

import sqlglot
from fastapi import status
from sqlglot import exp
from sqlglot.errors import SqlglotError
from sqlglot.tokenizer_core import TokenType

from bibuilder.core.errors import ApiError

# sqlglot logs a piece of the SQL when it meets unsupported syntax. User SQL is never logged.
logging.getLogger("sqlglot").setLevel(logging.CRITICAL)

_DIALECT = "postgres"

# Functions that are callable from a SELECT but do more than read the user's tables. Functions a
# client wrote cannot be listed here: the read-only role and transaction are the protection there.
_DENIED_FUNCTIONS = re.compile(
    r"""
      pg_sleep(_for|_until)?
    | set_config | nextval | setval
    # Act on the server or on other sessions.
    | pg_(terminate|cancel)_backend | pg_notify | pg_promote | pg_reload_conf | pg_rotate_logfile
    | pg_(try_)?advisory_.* | pg_switch_wal | pg_wal_.* | pg_create_.* | pg_drop_.* | pg_log_.*
    | pg_backup_.* | pg_(start|stop)_backup | pg_stat_reset.* | pg_stat_statements_reset
    | pg_replication_.* | pg_logical_.* | pg_export_snapshot | pg_prewarm
    # Read or write server files and large objects.
    | pg_read_.* | pg_ls_.* | pg_stat_file | pg_file_.* | pg_current_logfile
    | lo_.* | lowrite | loread
    # Run SQL given as text, which would bypass this guard.
    | (query|table|cursor|schema|database)_to_xml.* | ts_stat | ts_rewrite
    | crosstab.* | connectby | xpath_table
    # Reach other servers.
    | dblink.* | postgres_fdw_.* | http | http_.* | query_export_to_s3 | table_import_from_s3
    | invoke  # aws_lambda
    """,
    re.VERBOSE | re.IGNORECASE,
)

_WRITES = (exp.Insert, exp.Update, exp.Delete, exp.Merge)


@dataclass(frozen=True, slots=True)
class GuardedQuery:
    """SQL that passed the guard. Only `guard` creates it; the executor accepts nothing else."""

    sql: str
    row_cap: int
    """Most rows to show. The SQL may fetch one more, which tells that the result was cut."""


def _rejected(reason: str) -> ApiError:
    return ApiError(status.HTTP_422_UNPROCESSABLE_CONTENT, "sql_rejected", reason)


def _parse(sql: str) -> exp.Query:
    try:
        # A Semicolon node is only a comment after the last statement.
        statements = [
            statement
            for statement in sqlglot.parse(sql, dialect=_DIALECT)
            if statement is not None and not isinstance(statement, exp.Semicolon)
        ]
    except SqlglotError, RecursionError:
        raise _rejected(
            "This SQL could not be understood, so it was not run. Check the syntax."
        ) from None
    if not statements:
        raise _rejected("There is no SQL to run.")
    if len(statements) > 1:
        raise _rejected("Only one statement can run at a time.")
    statement = statements[0]
    if not isinstance(statement, (exp.Select, exp.SetOperation, exp.Subquery)):
        raise _rejected("Only SELECT queries can run. This app never changes a database.")
    return statement


def _check_nodes(query: exp.Query) -> None:
    for node in query.walk():
        if isinstance(node, _WRITES):
            raise _rejected("A query cannot insert, update or delete data, even inside WITH.")
        if isinstance(node, exp.Into):
            raise _rejected("SELECT INTO creates a table, which is not allowed.")
        if isinstance(node, exp.Lock):
            raise _rejected("Locking rows (FOR UPDATE, FOR SHARE) is not allowed.")
        if isinstance(node, (exp.Placeholder, exp.Parameter)):
            raise _rejected("Parameters such as $1 or :name have no value here. Write the value.")
        if isinstance(node, (exp.Command, exp.DDL, exp.Copy, exp.Set)) and not isinstance(
            node, exp.Query
        ):
            raise _rejected("Only SELECT queries can run. This app never changes a database.")


def _check_functions(sql: str) -> None:
    """Look at the final text, so a name is found however it was written or parsed."""
    tokens = sqlglot.tokenize(sql, dialect=_DIALECT)
    for token, following in pairwise(tokens):
        if following.token_type == TokenType.L_PAREN and _DENIED_FUNCTIONS.fullmatch(token.text):
            raise _rejected(f"The function {token.text.lower()} is not allowed.")


def _apply_limit(query: exp.Query, row_cap: int) -> None:
    fetch_limit = exp.Literal.number(row_cap + 1)
    current = query.args.get("limit")
    wanted: exp.Expression | None = None
    if isinstance(current, exp.Fetch):
        options = current.args.get("limit_options")
        if options and (options.args.get("with_ties") or options.args.get("percent")):
            raise _rejected("FETCH with TIES or PERCENT is not supported. Use LIMIT.")
        # FETCH FIRST ROW ONLY has no count and means one row.
        wanted = current.args.get("count") or exp.Literal.number(1)
    elif isinstance(current, exp.Limit):
        wanted = current.expression

    if wanted is None or isinstance(wanted, exp.Null) or wanted.name.upper() == "ALL":
        limit: exp.Expression = fetch_limit
    elif isinstance(wanted, exp.Literal) and wanted.name.isdigit():
        limit = wanted if int(wanted.name) <= row_cap else fetch_limit
    else:
        # A computed limit is only known by the database. LEAST ignores NULL, which means no limit.
        limit = exp.Least(this=wanted.copy(), expressions=[fetch_limit])
    query.set("limit", exp.Limit(expression=limit))


def guard(sql: str, *, row_cap: int) -> GuardedQuery:
    """Return the only form of `sql` that may run, or raise ApiError with the reason.

    The result is written again from the parsed query, so what runs is what was checked.
    """
    query = _parse(sql)
    try:
        _check_nodes(query)
        _apply_limit(query, row_cap)
        safe_sql = query.sql(
            dialect=_DIALECT, pretty=True, comments=False, normalize_functions=False
        )
        _check_functions(safe_sql)
    except SqlglotError, RecursionError:
        raise _rejected("This SQL is too complex to check, so it was not run.") from None
    return GuardedQuery(sql=safe_sql, row_cap=row_cap)
