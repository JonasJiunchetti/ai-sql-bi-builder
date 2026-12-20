"""Admins manage users (F011): add, change role, reset a password, delete for good."""

from fastapi import status
from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from bibuilder.core.errors import ApiError
from bibuilder.modules.accounts import _holdings, _sessions
from bibuilder.modules.accounts._models import User
from bibuilder.modules.accounts._passwords import hash_password
from bibuilder.modules.accounts._schemas import (
    DirectoryEntry,
    NewUser,
    UserCreate,
    UserOut,
    UserUpdate,
)
from bibuilder.modules.accounts._service import add_user

RECEIVER_ROLES: frozenset[str] = frozenset({"builder", "admin"})
"""Who can receive a leaving user's dashboards: those who can edit dashboards."""


def _not_found() -> ApiError:
    return ApiError(status.HTTP_404_NOT_FOUND, "user_not_found", "This user does not exist.")


async def _lock_admin_changes(db: AsyncSession) -> None:
    """Two admins changing roles at once must not leave the app without an admin."""
    await db.execute(text("SELECT pg_advisory_xact_lock(hashtext('bibuilder.admins'))"))


async def _get(db: AsyncSession, user_id: int, *, lock: bool = False) -> User:
    user = await db.get(User, user_id, with_for_update=lock)
    if user is None:
        raise _not_found()
    return user


async def _admin_count(db: AsyncSession) -> int:
    return int(
        await db.scalar(select(func.count()).select_from(User).where(User.role == "admin")) or 0
    )


def _out(user: User, counts: dict[str, dict[int, int]]) -> UserOut:
    return UserOut(
        id=user.id,
        email=user.email,
        name=user.name,
        role=user.role,
        must_change_password=user.must_change_password,
        dashboard_count=counts.get("dashboards", {}).get(user.id, 0),
    )


async def list_users(db: AsyncSession) -> list[UserOut]:
    users = await db.scalars(select(User).order_by(func.lower(User.name), User.id))
    counts = await _holdings.counts(db)
    return [_out(user, counts) for user in users]


async def directory(db: AsyncSession) -> list[DirectoryEntry]:
    """Names and emails only, for pickers (F013)."""
    users = await db.scalars(select(User).order_by(func.lower(User.name), User.id))
    return [DirectoryEntry(id=u.id, name=u.name, email=u.email, role=u.role) for u in users]


async def create(db: AsyncSession, data: UserCreate) -> UserOut:
    user = await add_user(
        db,
        NewUser(email=data.email, name=data.name, role=data.role, password=data.temporary_password),
        must_change_password=True,
    )
    await db.commit()
    return _out(user, {})


async def _receiver(db: AsyncSession, receiver_id: int | None, leaving: User) -> User:
    if receiver_id is None or receiver_id == leaving.id:
        raise ApiError(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            "invalid_receiver",
            "Choose another builder or admin to receive the dashboards.",
        )
    receiver = await db.get(User, receiver_id, with_for_update=True)
    if receiver is None or receiver.role not in RECEIVER_ROLES:
        raise ApiError(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            "invalid_receiver",
            "Only a builder or an admin can receive dashboards, because only they can edit them.",
        )
    return receiver


async def _hand_over_if_needed(
    db: AsyncSession, user: User, receiver_id: int | None, *, doing: str
) -> None:
    """Refuses with the user's dashboards when no receiver was chosen; otherwise moves them."""
    owned = await _holdings.owned_by(db, user.id)
    if not owned:
        return
    if receiver_id is None:
        names = ", ".join(f"“{h.name}”" for items in owned.values() for h in items)
        raise ApiError(
            status.HTTP_409_CONFLICT,
            "receiver_required",
            f"{user.name} owns dashboards ({names}). Choose a builder or admin to receive them "
            f"before you {doing}.",
            extra={
                kind: [{"id": h.id, "name": h.name} for h in items] for kind, items in owned.items()
            },
        )
    receiver = await _receiver(db, receiver_id, user)
    await _holdings.hand_over(db, user.id, receiver.id)


def _refuse(message: str) -> ApiError:
    return ApiError(status.HTTP_409_CONFLICT, "not_allowed", message)


async def update(db: AsyncSession, actor: User, user_id: int, data: UserUpdate) -> UserOut:
    await _lock_admin_changes(db)
    user = await _get(db, user_id, lock=True)
    if data.name is not None:
        user.name = data.name
    if data.role is not None and data.role != user.role:
        if user.id == actor.id:
            raise _refuse("You cannot change your own role. Ask another admin.")
        if user.role == "admin" and await _admin_count(db) <= 1:
            raise _refuse(f"{user.name} is the last admin and must stay one.")
        if data.role == "viewer":
            await _hand_over_if_needed(db, user, data.receiver_id, doing="make them a viewer")
        user.role = data.role
        # The new role applies from the next request (foundations constraint 6).
        await _sessions.end_all(db, user.id)
    await db.commit()
    return _out(user, await _holdings.counts(db))


async def reset_password(db: AsyncSession, actor: User, user_id: int, password: str) -> None:
    user = await _get(db, user_id, lock=True)
    if user.id == actor.id:
        raise _refuse("Use “Change password” in your user menu for your own account.")
    user.password_hash = await hash_password(password)
    user.must_change_password = True
    user.failed_attempts = 0
    user.locked_until = None
    await _sessions.end_all(db, user.id)
    await db.commit()


async def delete(db: AsyncSession, actor: User, user_id: int, receiver_id: int | None) -> None:
    """One transaction: dashboards to the receiver, then shares and sessions (database
    cascades), then the user row. Nothing else of the user is kept."""
    await _lock_admin_changes(db)
    user = await _get(db, user_id, lock=True)
    if user.id == actor.id:
        raise _refuse("You cannot delete your own account. Ask another admin.")
    if user.role == "admin" and await _admin_count(db) <= 1:
        raise _refuse(f"{user.name} is the last admin and cannot be deleted.")
    await _hand_over_if_needed(db, user, receiver_id, doing="delete them")
    await db.delete(user)
    await db.commit()
