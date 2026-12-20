"""Signed-in test clients. Users and sessions are written straight to the test database, with one
password hash made per test run, so signing in costs no Argon2 time per test."""

import secrets
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from functools import lru_cache

from argon2 import PasswordHasher
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from bibuilder.core.db import get_sessionmaker
from bibuilder.modules.accounts import Role, User
from bibuilder.modules.accounts._models import Session
from bibuilder.modules.accounts._sessions import COOKIE, now, token_hash

PASSWORD = "correct horse battery staple"


@lru_cache
def password_hash() -> str:
    return PasswordHasher().hash(PASSWORD)


async def add_user(
    role: Role = "admin",
    *,
    email: str | None = None,
    name: str | None = None,
    must_change_password: bool = False,
) -> User:
    tag = secrets.token_hex(4)
    user = User(
        email=email or f"{role}-{tag}@example.test",
        name=name or f"{role.title()} {tag}",
        role=role,
        password_hash=password_hash(),
        must_change_password=must_change_password,
    )
    async with get_sessionmaker()() as db:
        db.add(user)
        await db.commit()
    return user


async def start_session(user_id: int) -> str:
    token = secrets.token_urlsafe(32)
    at = now()
    async with get_sessionmaker()() as db:
        db.add(
            Session(user_id=user_id, token_hash=token_hash(token), created_at=at, last_used_at=at)
        )
        await db.commit()
    return token


@asynccontextmanager
async def signed_in_client(app: FastAPI, user: User) -> AsyncIterator[AsyncClient]:
    token = await start_session(user.id)
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test", cookies={COOKIE: token}
    ) as client:
        yield client


async def add_connection(body: dict[str, object]) -> int:
    """Adds a connection as a new admin: only admins add connections (F012)."""
    from bibuilder.main import create_app

    async with signed_in_client(create_app(), await add_user("admin")) as admin:
        response = await admin.post("/api/connections", json=body)
    assert response.status_code == 201, response.text
    return int(response.json()["id"])
