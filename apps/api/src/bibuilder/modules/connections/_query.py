"""Runs a guarded query on a user database and returns the shared result shape."""

import asyncio
from typing import Any

import psycopg
from fastapi import status
from psycopg import AsyncConnection
from psycopg.pq.abc import PGresult

from bibuilder.core.errors import ApiError
from bibuilder.modules.connections._schemas import (
    ColumnKind,
    ConnectionDetails,
    QueryResult,
    ResultColumn,
    ResultValue,
)
from bibuilder.modules.connections._target import open_read_only
from bibuilder.modules.sqlguard import GuardedQuery

_TRANSFER_GRACE_S = 5

_INTEGER_OIDS = {21, 23}  # int2, int4
_FLOAT_OIDS = {700, 701}
_BOOLEAN_OID = 16
_KINDS: dict[int, ColumnKind] = {
    **dict.fromkeys((*_INTEGER_OIDS, *_FLOAT_OIDS, 20, 1700), "number"),  # plus int8, numeric
    **dict.fromkeys((18, 19, 25, 1042, 1043, 2950), "text"),  # char, name, text, varchar, uuid
    1082: "date",
    1114: "datetime",
    1184: "datetime",
    _BOOLEAN_OID: "boolean",
}


def convert(raw: bytes | None, oid: int) -> ResultValue:
    """Turn Postgres's text form into JSON. Unknown types keep the text Postgres wrote."""
    if raw is None:
        return None
    text = raw.decode("utf-8", errors="replace")
    if oid in _INTEGER_OIDS:
        return int(text)
    if oid in _FLOAT_OIDS:
        # JSON has no NaN or Infinity.
        return text if text.lstrip("-") in ("NaN", "Infinity") else float(text)
    if oid == _BOOLEAN_OID:
        return text == "t"
    if _KINDS.get(oid) == "datetime":
        return _iso_datetime(text)
    return text


def _iso_datetime(text: str) -> str:
    """2026-01-31 10:00:00+00 becomes 2026-01-31T10:00:00+00:00."""
    iso = text.replace(" ", "T", 1) if not text.endswith("BC") else text
    return f"{iso}:00" if len(iso) > 19 and iso[-3] in "+-" else iso


def _to_result(result: PGresult, query: GuardedQuery) -> QueryResult:
    oids = [result.ftype(i) for i in range(result.nfields)]
    rows = [
        [convert(result.get_value(row, column), oid) for column, oid in enumerate(oids)]
        for row in range(min(result.ntuples, query.row_cap))
    ]
    return QueryResult(
        columns=[
            ResultColumn(
                name=(result.fname(i) or b"").decode("utf-8", errors="replace"),
                kind=_KINDS.get(oid, "other"),
            )
            for i, oid in enumerate(oids)
        ],
        rows=rows,
        truncated=result.ntuples > query.row_cap,
        sql=query.sql,
    )


def _query_error(exc: psycopg.Error) -> ApiError:
    message = exc.diag.message_primary
    if message is None:
        return ApiError(
            status.HTTP_502_BAD_GATEWAY,
            "connection_lost",
            "The database closed the connection while the query was running. Try again.",
        )
    hint = f" Hint: {exc.diag.message_hint}" if exc.diag.message_hint else ""
    return ApiError(
        status.HTTP_422_UNPROCESSABLE_CONTENT, "query_failed", f"The database said: {message}{hint}"
    )


def _timed_out(timeout_ms: int) -> ApiError:
    return ApiError(
        status.HTTP_504_GATEWAY_TIMEOUT,
        "query_timeout",
        f"The query took longer than {timeout_ms / 1000:g} seconds and was cancelled. "
        "Try a smaller period or fewer rows.",
    )


async def _execute(conn: AsyncConnection[tuple[Any, ...]], query: GuardedQuery) -> QueryResult:
    # The guard reads backslashes in strings the standard way; make sure the server does too.
    await conn.execute("SET LOCAL standard_conforming_strings = on")
    await conn.execute("SET LOCAL datestyle = 'ISO'")
    # Pipeline mode sends one statement per message, so the server itself refuses a second one.
    async with conn.pipeline():
        cursor = await conn.execute(query.sql.encode())
    if cursor.pgresult is None:  # cannot happen for a query that did not raise
        raise RuntimeError("The query returned no result")
    return _to_result(cursor.pgresult, query)


async def run_query(
    details: ConnectionDetails, query: GuardedQuery, timeout_ms: int
) -> QueryResult:
    """`timeout_ms` is the admin's query timeout (RuntimeSettings.query_timeout_ms)."""
    async with open_read_only(details, statement_timeout_ms=timeout_ms) as conn:
        try:
            # statement_timeout stops the query; this also stops a server that went silent.
            async with asyncio.timeout(timeout_ms / 1000 + _TRANSFER_GRACE_S):
                return await _execute(conn, query)
        except psycopg.errors.QueryCanceled, TimeoutError:
            raise _timed_out(timeout_ms) from None
        except psycopg.Error as exc:
            raise _query_error(exc) from None
