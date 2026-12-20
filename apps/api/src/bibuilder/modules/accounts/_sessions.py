"""Server-side sessions (foundations Part B, "Sign-in sessions and roles").

The cookie holds a random 256-bit token; the database stores only its SHA-256, so a database leak
gives no usable session.
"""

import hashlib
import secrets
from datetime import UTC, datetime, timedelta

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from bibuilder.core.config import get_settings
from bibuilder.modules.accounts._models import Session, User

COOKIE = "bibuilder_session"
TOUCH_AFTER = timedelta(minutes=1)
"""How stale `last_used_at` may get before a request writes it again."""


def now() -> datetime:
    return datetime.now(UTC)


def token_hash(token: str) -> bytes:
    return hashlib.sha256(token.encode()).digest()


def new_token() -> str:
    return secrets.token_urlsafe(32)


def max_age() -> timedelta:
    return timedelta(days=get_settings().session_max_days)


def _expired(row: Session, at: datetime) -> bool:
    settings = get_settings()
    return at >= row.created_at + timedelta(
        days=settings.session_max_days
    ) or at >= row.last_used_at + timedelta(days=settings.session_idle_days)


async def start(db: AsyncSession, user_id: int) -> str:
    """Adds the session; the caller commits."""
    token = new_token()
    at = now()
    db.add(Session(user_id=user_id, token_hash=token_hash(token), created_at=at, last_used_at=at))
    return token


async def user_for(db: AsyncSession, token: str) -> User | None:
    """The session's user, or None when the token is unknown or the session has ended."""
    found = (
        await db.execute(
            select(Session, User)
            .join(User, User.id == Session.user_id)
            .where(Session.token_hash == token_hash(token))
        )
    ).one_or_none()
    if found is None:
        return None
    row, user = found._tuple()
    at = now()
    if _expired(row, at):
        await db.delete(row)
        await db.commit()
        return None
    if at - row.last_used_at >= TOUCH_AFTER:
        row.last_used_at = at
        await db.commit()
    return user


async def end(db: AsyncSession, token: str) -> None:
    await db.execute(delete(Session).where(Session.token_hash == token_hash(token)))


async def end_all(db: AsyncSession, user_id: int, *, keep: str | None = None) -> None:
    """Every session of the user, except the one whose token is `keep`. The caller commits."""
    query = delete(Session).where(Session.user_id == user_id)
    if keep is not None:
        query = query.where(Session.token_hash != token_hash(keep))
    await db.execute(query)
