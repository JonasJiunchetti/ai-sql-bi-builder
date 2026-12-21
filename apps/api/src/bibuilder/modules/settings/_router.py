"""The admin Settings page's API (F016). Every route is for admins only."""

from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from bibuilder.core.db import get_session
from bibuilder.modules.accounts import RequireRole, User
from bibuilder.modules.settings import _service
from bibuilder.modules.settings._schemas import (
    CheckResult,
    SettingList,
    SettingOut,
    SettingsCheck,
    SettingWrite,
)

router = APIRouter(prefix="/admin/settings", tags=["settings"])

Session = Annotated[AsyncSession, Depends(get_session)]
Admin = Annotated[User, Depends(RequireRole("admin", "manage settings"))]


@router.get("")
async def list_settings(session: Session, _: Admin) -> SettingList:
    return await _service.list_settings(session)


@router.post("/test")
async def check_settings(data: SettingsCheck, session: Session, _: Admin) -> CheckResult:
    return await _service.check_group(session, data.group, data.values)


@router.put("/{key}")
async def save_setting(key: str, data: SettingWrite, session: Session, admin: Admin) -> SettingOut:
    return await _service.save(session, key, data.value, admin)


@router.delete("/{key}")
async def reset_setting(key: str, session: Session, admin: Admin) -> SettingOut:
    return await _service.reset(session, key, admin)
