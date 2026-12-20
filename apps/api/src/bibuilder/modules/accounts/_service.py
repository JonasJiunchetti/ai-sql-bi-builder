"""Accounts: sign-in, lockout, password changes and creating users."""

from datetime import timedelta

from fastapi import status
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from bibuilder.core.errors import ApiError
from bibuilder.modules.accounts import _sessions
from bibuilder.modules.accounts._models import User
from bibuilder.modules.accounts._passwords import hash_password, needs_rehash, verify_password
from bibuilder.modules.accounts._schemas import NewUser

MAX_FAILED_ATTEMPTS = 10
LOCK_TIME = timedelta(minutes=15)

WRONG_CREDENTIALS = "Wrong email or password."
LOCKED = (
    "Too many failed sign-ins for this account. Wait 15 minutes, then try again, "
    "or ask an admin to reset the password."
)


def _wrong() -> ApiError:
    return ApiError(status.HTTP_401_UNAUTHORIZED, "wrong_credentials", WRONG_CREDENTIALS)


async def sign_in(db: AsyncSession, email: str, password: str) -> tuple[User, str]:
    """The user and a new session token. The same answer whether or not the email exists."""
    email = email.strip().lower()
    # Locked, so two attempts at once cannot both read the same failure count.
    user = await db.scalar(select(User).where(User.email == email).with_for_update())
    at = _sessions.now()
    if user is not None and user.locked_until is not None and user.locked_until > at:
        await verify_password(None, password)  # the same time as any other answer
        await db.rollback()
        raise ApiError(status.HTTP_429_TOO_MANY_REQUESTS, "account_locked", LOCKED)
    # Always checked, also for an unknown email (against a dummy hash), so both take as long.
    matches = await verify_password(user.password_hash if user else None, password)
    if user is None or not matches:
        if user is not None:
            user.failed_attempts += 1
            if user.failed_attempts >= MAX_FAILED_ATTEMPTS:
                user.failed_attempts = 0
                user.locked_until = at + LOCK_TIME
            await db.commit()
        else:
            await db.rollback()
        raise _wrong()
    user.failed_attempts = 0
    user.locked_until = None
    if needs_rehash(user.password_hash):
        user.password_hash = await hash_password(password)
    token = await _sessions.start(db, user.id)
    await db.commit()
    return user, token


async def change_password(
    db: AsyncSession, user_id: int, token: str, current: str, new: str
) -> None:
    """Asks for the current password; ends the user's other sessions."""
    user = await db.get(User, user_id, with_for_update=True)
    assert user is not None
    if not await verify_password(user.password_hash, current):
        await db.rollback()
        raise ApiError(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            "wrong_password",
            "The current password is wrong.",
        )
    if current == new:
        await db.rollback()
        raise ApiError(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            "same_password",
            "Choose a password different from the current one.",
        )
    user.password_hash = await hash_password(new)
    user.must_change_password = False
    await _sessions.end_all(db, user_id, keep=token)
    await db.commit()


def email_taken(email: str) -> ApiError:
    return ApiError(
        status.HTTP_409_CONFLICT, "email_taken", f"There is already a user with the email {email}."
    )


async def add_user(db: AsyncSession, data: NewUser, *, must_change_password: bool) -> User:
    """Adds and flushes the user; the caller commits."""
    taken = await db.scalar(select(User.id).where(User.email == data.email))
    if taken is not None:
        raise email_taken(data.email)
    user = User(
        email=data.email,
        name=data.name,
        role=data.role,
        password_hash=await hash_password(data.password),
        must_change_password=must_change_password,
    )
    db.add(user)
    try:
        await db.flush()
    except IntegrityError:
        await db.rollback()
        raise email_taken(data.email) from None
    return user


async def admin_exists(db: AsyncSession) -> bool:
    return bool(await db.scalar(select(User.id).where(User.role == "admin").limit(1)))


class AdminExistsError(Exception):
    """`create-admin` is only for the first admin."""


async def create_first_admin(db: AsyncSession, data: NewUser) -> User:
    """Refuses when any admin exists. The caller commits, after giving ownerless dashboards
    to this admin in the same transaction."""
    # Two create-admin runs at once must not both find no admin.
    await db.execute(text("SELECT pg_advisory_xact_lock(hashtext('bibuilder.create_admin'))"))
    if await admin_exists(db):
        raise AdminExistsError
    return await add_user(db, data.model_copy(update={"role": "admin"}), must_change_password=False)
