"""Test setup: a dedicated test database in the db service, migrated to head once per session."""

import os
from collections.abc import AsyncIterator, Iterator

import psycopg
import pytest
from alembic import command
from alembic.config import Config
from httpx import ASGITransport, AsyncClient
from psycopg import sql

from bibuilder.core.config import get_settings
from bibuilder.core.db import get_engine, get_sessionmaker

API_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _test_db_name() -> str:
    return f"{os.environ['POSTGRES_DB']}_test"


@pytest.fixture(scope="session", autouse=True)
def test_database() -> Iterator[str]:
    """Create the test database if needed, point the app at it and migrate it."""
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
async def client() -> AsyncIterator[AsyncClient]:
    from bibuilder.main import create_app

    app = create_app()
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        yield ac
    await get_engine().dispose()
