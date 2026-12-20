"""F010: `bin/dev create-admin` (python -m bibuilder.cli create_admin)."""

import argparse
import io
import time
from collections.abc import AsyncIterator

import pytest
from argon2 import PasswordHasher
from httpx import AsyncClient
from sqlalchemy import select, text

from bibuilder import cli
from bibuilder.core.db import get_engine, get_sessionmaker
from bibuilder.modules.accounts import User
from tests.auth import PASSWORD, add_user


def _args(email: str) -> argparse.Namespace:
    return argparse.Namespace(
        command="create_admin", email=email, name="First Admin", password_stdin=True
    )


@pytest.fixture
async def no_admin(no_connections: None) -> AsyncIterator[None]:
    """Other tests leave admins behind: hide them as builders for the length of a test. After
    `no_connections`, whose signed-in client adds an admin of its own."""
    async with get_engine().begin() as conn:
        ids = list(
            await conn.scalars(
                text("UPDATE users SET role = 'builder' WHERE role = 'admin' RETURNING id")
            )
        )
    yield
    async with get_engine().begin() as conn:
        await conn.execute(
            text("UPDATE users SET role = 'admin' WHERE id = ANY(:ids)"), {"ids": ids}
        )


@pytest.mark.usefixtures("no_admin", "encryption_key")
async def test_creates_the_first_admin_who_gets_older_dashboards(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    # A dashboard saved before M3: no owner.
    async with get_engine().begin() as conn:
        connection_id = await conn.scalar(
            text(
                "INSERT INTO connections (name, host, port, database, username, password_encrypted,"
                " tls_mode, is_sample) VALUES ('Old', 'db', 5432, 'x', 'y', 'z', 'prefer', false)"
                " RETURNING id"
            )
        )
        await conn.execute(
            text("INSERT INTO dashboards (name, connection_id) VALUES ('Before M3', :c)"),
            {"c": connection_id},
        )

    email = f"first.admin.{time.time_ns()}@example.test"
    monkeypatch.setattr("sys.stdin", io.StringIO("a strong first password\n"))
    assert await cli._run(_args(email.replace("first", "First"))) == 0
    assert f"Created admin {email}" in capsys.readouterr().out

    async with get_sessionmaker()() as db:
        admin = await db.scalar(select(User).where(User.email == email))
        assert admin is not None
        assert (admin.role, admin.name, admin.must_change_password) == (
            "admin",
            "First Admin",
            False,
        )
        assert PasswordHasher().verify(admin.password_hash, "a strong first password")
        owner = await db.scalar(text("SELECT owner_id FROM dashboards WHERE name = 'Before M3'"))
        assert owner == admin.id

    # Run again: it refuses, and nothing changes.
    monkeypatch.setattr("sys.stdin", io.StringIO("another strong password\n"))
    assert await cli._run(_args("second@example.test")) == 1
    assert "an admin already exists" in capsys.readouterr().err
    async with get_engine().connect() as conn:
        assert (
            await conn.scalar(
                text("SELECT count(*) FROM users WHERE email = 'second@example.test'")
            )
            == 0
        )


async def test_refuses_when_an_admin_exists(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    await add_user("admin")
    monkeypatch.setattr("sys.stdin", io.StringIO("a strong first password\n"))
    assert await cli._run(_args("late@example.test")) == 1
    assert "an admin already exists" in capsys.readouterr().err


@pytest.mark.usefixtures("no_admin")
async def test_a_taken_email_is_refused_with_a_message(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    viewer = await add_user("viewer")
    monkeypatch.setattr("sys.stdin", io.StringIO("a strong first password\n"))
    assert await cli._run(_args(viewer.email)) == 1
    assert "There is already a user with the email" in capsys.readouterr().err


@pytest.mark.usefixtures("no_admin")
async def test_a_short_password_is_refused(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr("sys.stdin", io.StringIO("short\n"))
    assert await cli._run(_args("short@example.test")) == 1
    assert "at least 12 characters" in capsys.readouterr().err


async def test_an_outdated_hash_is_replaced_at_sign_in(anon_client: AsyncClient) -> None:
    user = await add_user("viewer")
    weak = PasswordHasher(time_cost=1, memory_cost=8, parallelism=1).hash(PASSWORD)
    async with get_engine().begin() as conn:
        await conn.execute(
            text("UPDATE users SET password_hash = :h WHERE id = :id"), {"h": weak, "id": user.id}
        )
    response = await anon_client.post(
        "/api/auth/login", json={"email": user.email, "password": PASSWORD}
    )
    assert response.status_code == 200
    async with get_engine().connect() as conn:
        stored = await conn.scalar(
            text("SELECT password_hash FROM users WHERE id = :id"), {"id": user.id}
        )
    assert stored != weak
    assert stored.startswith("$argon2id$v=19$m=65536")
