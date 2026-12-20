from typing import Annotated

from fastapi import APIRouter, Depends, status

from bibuilder.modules.accounts import _users
from bibuilder.modules.accounts._deps import Db, RequireRole
from bibuilder.modules.accounts._models import User
from bibuilder.modules.accounts._schemas import (
    Directory,
    PasswordReset,
    UserCreate,
    UserList,
    UserOut,
    UserUpdate,
)

router = APIRouter(prefix="/users", tags=["users"])

Admin = Annotated[User, Depends(RequireRole("admin", "manage users"))]
Builder = Annotated[User, Depends(RequireRole("builder", "see the list of users"))]


@router.get("")
async def list_users(db: Db, _: Admin) -> UserList:
    return UserList(users=await _users.list_users(db))


@router.get("/directory")
async def directory(db: Db, _: Builder) -> Directory:
    """Names and emails only, to pick people to share a dashboard with (F013)."""
    return Directory(users=await _users.directory(db))


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_user(data: UserCreate, db: Db, _: Admin) -> UserOut:
    return await _users.create(db, data)


@router.patch("/{user_id}")
async def update_user(user_id: int, data: UserUpdate, db: Db, admin: Admin) -> UserOut:
    """Name and role. Making an owner of dashboards a viewer needs `receiver_id`."""
    return await _users.update(db, admin, user_id, data)


@router.post("/{user_id}/password", status_code=status.HTTP_204_NO_CONTENT)
async def reset_password(user_id: int, data: PasswordReset, db: Db, admin: Admin) -> None:
    """A new temporary password; the user's sessions end."""
    await _users.reset_password(db, admin, user_id, data.temporary_password)


@router.delete("/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_user(user_id: int, db: Db, admin: Admin, receiver_id: int | None = None) -> None:
    """For good. An owner of dashboards needs `receiver_id`, a builder or admin."""
    await _users.delete(db, admin, user_id, receiver_id)
