"""Opens connections to user databases. Every session is read-only and time-limited."""

import asyncio
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

import psycopg
from fastapi import status
from psycopg import AsyncConnection, sql
from sqlalchemy import text

from bibuilder.core.db import get_engine
from bibuilder.core.errors import ApiError
from bibuilder.modules.connections._schemas import ConnectionDetails

logger = logging.getLogger(__name__)

CONNECT_TIMEOUT_S = 8
CHECK_TIMEOUT_MS = 5_000

_LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1", "0.0.0.0"}
_IDENTITY_SQL = "SELECT host(inet_server_addr()), inet_server_port(), current_database()"


def _failure(code: str, message: str) -> ApiError:
    return ApiError(status.HTTP_422_UNPROCESSABLE_CONTENT, code, message)


def _unreachable_hint(details: ConnectionDetails) -> str:
    if details.host in _LOCAL_HOSTS:
        return (
            f' "{details.host}" here means the app\'s own container, not your computer. Use an '
            "address the container can reach."
        )
    return " Check the host and port, and that the database accepts connections from this app."


def connect_error(details: ConnectionDetails, exc: BaseException) -> ApiError:
    """Map a driver error to a message the user can act on. Raw driver text is never shown."""
    where = f"{details.host}:{details.port}"
    if isinstance(exc, (TimeoutError, psycopg.errors.ConnectionTimeout)):
        return _failure(
            "connection_timeout",
            f"{where} did not answer in time.{_unreachable_hint(details)}",
        )
    reason = str(exc).lower()
    if "password authentication failed" in reason or "no password supplied" in reason:
        return _failure("wrong_credentials", "The database refused the user or password.")
    if "database" in reason and "does not exist" in reason:
        return _failure(
            "unknown_database", f'There is no database called "{details.database}" on {where}.'
        )
    if any(t in reason for t in ("resolve", "name or service not known", "getaddrinfo")):
        return _failure("unknown_host", f'The host "{details.host}" was not found.')
    if any(t in reason for t in ("refused", "unreachable", "no route to host")):
        return _failure(
            "unreachable",
            f"Nothing accepted the connection at {where}.{_unreachable_hint(details)}",
        )
    if "timeout" in reason or "timed out" in reason:
        return _failure(
            "connection_timeout",
            f"{where} did not answer in time.{_unreachable_hint(details)}",
        )
    if "does not support ssl" in reason:
        return _failure(
            "tls_unsupported",
            'The server does not support TLS. Choose TLS mode "prefer" or "disable".',
        )
    if "pg_hba.conf" in reason or "permission denied for database" in reason:
        return _failure(
            "not_allowed",
            "The server does not allow this user to open this database from here. "
            "It may require TLS or a permission.",
        )
    if "too many" in reason or "remaining connection slots" in reason:
        return _failure("too_many_connections", "The database has no free connections. Try again.")
    logger.warning("Unmapped connection error: %s", type(exc).__name__)
    return _failure("connection_failed", f"Could not connect to {where}. Check the details.")


@asynccontextmanager
async def open_read_only(
    details: ConnectionDetails, *, statement_timeout_ms: int
) -> AsyncIterator[AsyncConnection[tuple[Any, ...]]]:
    """Yield a connection inside a READ ONLY transaction that is always rolled back."""
    try:
        async with asyncio.timeout(CONNECT_TIMEOUT_S):
            conn = await AsyncConnection.connect(
                host=details.host,
                port=details.port,
                dbname=details.database,
                user=details.username,
                password=details.password.get_secret_value(),
                sslmode=details.tls_mode,
                connect_timeout=CONNECT_TIMEOUT_S,
                application_name="ai-sql-bi-builder",
                client_encoding="utf8",
                # Poolers such as PgBouncer do not keep prepared statements.
                prepare_threshold=None,
            )
    except (psycopg.Error, OSError, TimeoutError) as exc:
        raise connect_error(details, exc) from None
    try:
        await conn.set_read_only(True)
        await conn.execute(
            sql.SQL("SET LOCAL statement_timeout = {}").format(sql.Literal(statement_timeout_ms))
        )
        yield conn
    finally:
        await conn.close()


async def check(details: ConnectionDetails) -> None:
    """Connect once. Raises ApiError when it fails or when the target is the app's own database."""
    async with open_read_only(details, statement_timeout_ms=CHECK_TIMEOUT_MS) as conn:
        try:
            target = await (await conn.execute(_IDENTITY_SQL)).fetchone()
        except psycopg.Error as exc:
            raise connect_error(details, exc) from None
    # Asking both servers who they are also catches other names and ports for the same database.
    async with get_engine().connect() as app_conn:
        own = (await app_conn.execute(text(_IDENTITY_SQL))).one()
    if target is not None and tuple(target) == tuple(own):
        raise _failure(
            "own_database", "This is the app's own database. Connect the database you want to ask."
        )
