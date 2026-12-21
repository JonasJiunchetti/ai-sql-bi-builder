"""Test setup: a dedicated test database in the db service, migrated to head once per session."""

import os
import secrets
from collections.abc import AsyncIterator, Callable, Iterator
from contextlib import AbstractAsyncContextManager, asynccontextmanager
from typing import Any

import psycopg
import pytest
from alembic import command
from alembic.config import Config
from cryptography.fernet import Fernet
from httpx import ASGITransport, AsyncClient
from psycopg import sql
from sqlalchemy import text

from bibuilder.core.config import get_settings
from bibuilder.core.db import get_engine, get_sessionmaker
from bibuilder.modules.accounts import Role, User
from tests.auth import add_user, signed_in_client
from tests.keys import use_keys

API_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _test_db_name() -> str:
    return f"{os.environ['POSTGRES_DB']}_test"


@pytest.fixture(scope="session", autouse=True)
def test_database() -> Iterator[str]:
    """Create the test database if needed, point the app at it and migrate it."""
    # Tests choose their own AI settings: ignore what .env holds (CI sets the fake provider).
    for variable in [*os.environ]:
        if variable == "APP_ENV" or variable.startswith(("LLM_", "GROQ_", "GEMINI_")):
            del os.environ[variable]
    get_settings.cache_clear()

    settings = get_settings()
    name = _test_db_name()
    admin_dsn = settings.database_url("postgres").replace("postgresql+psycopg", "postgresql")
    with psycopg.connect(admin_dsn, autocommit=True) as conn:
        exists = conn.execute("SELECT 1 FROM pg_database WHERE datname = %s", (name,)).fetchone()
        if not exists:
            conn.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(name)))

    os.environ["POSTGRES_DB"] = name
    get_settings.cache_clear()
    get_engine.cache_clear()
    get_sessionmaker.cache_clear()

    cfg = Config(os.path.join(API_DIR, "alembic.ini"))
    cfg.set_main_option("sqlalchemy.url", get_settings().database_url())
    command.upgrade(cfg, "head")
    yield name


@pytest.fixture
async def admin() -> User:
    return await add_user("admin")


@pytest.fixture
async def client(admin: User) -> AsyncIterator[AsyncClient]:
    """Signed in as an admin, who may call every route."""
    from bibuilder.main import create_app

    async with signed_in_client(create_app(), admin) as ac:
        yield ac
    await get_engine().dispose()


@pytest.fixture
async def anon_client() -> AsyncIterator[AsyncClient]:
    """No session cookie."""
    from bibuilder.main import create_app

    async with AsyncClient(transport=ASGITransport(app=create_app()), base_url="http://test") as ac:
        yield ac
    await get_engine().dispose()


ClientAs = Callable[[Role], AbstractAsyncContextManager[AsyncClient]]


@pytest.fixture
def client_as() -> ClientAs:
    """`async with client_as("viewer") as viewer:` signs in a new user with that role."""
    from bibuilder.main import create_app

    @asynccontextmanager
    async def make(role: Role) -> AsyncIterator[AsyncClient]:
        async with signed_in_client(create_app(), await add_user(role)) as ac:
            yield ac

    return make


TARGET_ROLES = ("bibuilder_test_reader", "bibuilder_test_no_access")

_TARGET_SQL = """
CREATE TABLE customers (id integer PRIMARY KEY, name text NOT NULL, secret text);
COMMENT ON TABLE customers IS 'People who buy';
COMMENT ON COLUMN customers.name IS 'Full name';
INSERT INTO customers VALUES (1, 'Ana', 'x'), (2, '', 'y'), (3, 'Caio 100%', 'z');
CREATE TABLE orders (
    id bigint PRIMARY KEY,
    customer_id integer REFERENCES customers (id),
    total numeric(10, 2),
    placed_on date
);
INSERT INTO orders VALUES (9007199254740993, 1, 10.50, '2026-01-31'), (2, 2, NULL, NULL);
CREATE VIEW order_totals AS SELECT customer_id, sum(total) AS total FROM orders GROUP BY 1;
CREATE TABLE salaries (id integer PRIMARY KEY, amount numeric);
GRANT SELECT (id, name) ON customers TO bibuilder_test_reader;
GRANT SELECT ON orders, order_totals TO bibuilder_test_reader;
"""


@pytest.fixture(scope="session")
def target_database(test_database: str) -> Iterator[dict[str, Any]]:
    """A second database standing in for a user's. Yields the details of its read-only role."""
    settings = get_settings()
    name = f"{test_database}_target"
    password = secrets.token_urlsafe(16)

    def dsn(database: str) -> str:
        return settings.database_url(database).replace("postgresql+psycopg", "postgresql")

    def drop(conn: psycopg.Connection[Any]) -> None:
        conn.execute(
            sql.SQL("DROP DATABASE IF EXISTS {} WITH (FORCE)").format(sql.Identifier(name))
        )
        for role in TARGET_ROLES:
            conn.execute(sql.SQL("DROP ROLE IF EXISTS {}").format(sql.Identifier(role)))

    with psycopg.connect(dsn("postgres"), autocommit=True) as conn:
        drop(conn)
        for role in TARGET_ROLES:
            conn.execute(
                sql.SQL("CREATE ROLE {} LOGIN PASSWORD {}").format(
                    sql.Identifier(role), sql.Literal(password)
                )
            )
        conn.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(name)))
    with psycopg.connect(dsn(name), autocommit=True) as conn:
        conn.execute(_TARGET_SQL)

    yield {
        "host": settings.postgres_host,
        "port": settings.postgres_port,
        "database": name,
        "username": TARGET_ROLES[0],
        "password": password,
        "tls_mode": "prefer",
    }

    with psycopg.connect(dsn("postgres"), autocommit=True) as conn:
        drop(conn)


@pytest.fixture
def encryption_key(monkeypatch: pytest.MonkeyPatch) -> str:
    key = Fernet.generate_key().decode()
    use_keys(monkeypatch, key)
    return key


@pytest.fixture
async def no_connections(client: AsyncClient) -> AsyncIterator[None]:
    """Start and finish with an empty connections table (test database only)."""

    async def clear() -> None:
        async with get_engine().begin() as conn:
            await conn.execute(text("DELETE FROM connections"))

    await clear()
    yield
    await clear()


@pytest.fixture
async def no_settings() -> AsyncIterator[None]:
    """Start and finish with no stored runtime settings (test database only)."""
    from tests.runtime import clear_settings

    await clear_settings()
    yield
    await clear_settings()
