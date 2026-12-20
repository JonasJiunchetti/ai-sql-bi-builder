"""Accounts: users, passwords, sessions, and who may call what.

Only this module imports argon2 (import-linter contract).
"""

from bibuilder.modules.accounts._deps import (
    RequireRole,
    check_origin,
    current_user,
    require_role,
    signed_in,
)
from bibuilder.modules.accounts._holdings import Holding, Holdings, register_holdings
from bibuilder.modules.accounts._models import ROLES, Role, User
from bibuilder.modules.accounts._router import router as auth_router
from bibuilder.modules.accounts._schemas import NewUser
from bibuilder.modules.accounts._service import AdminExistsError, admin_exists, create_first_admin
from bibuilder.modules.accounts._users_router import router as users_router

__all__ = [
    "ROLES",
    "AdminExistsError",
    "Holding",
    "Holdings",
    "NewUser",
    "RequireRole",
    "Role",
    "User",
    "admin_exists",
    "auth_router",
    "check_origin",
    "create_first_admin",
    "current_user",
    "register_holdings",
    "require_role",
    "signed_in",
    "users_router",
]
