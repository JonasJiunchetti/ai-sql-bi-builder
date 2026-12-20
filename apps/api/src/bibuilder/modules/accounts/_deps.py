"""Who is asking, and may they (foundations Part B, "Sign-in sessions and roles").

Every `/api` route declares a minimum role through `RequireRole`, or `signed_in` for the few
routes a user with a temporary password may still call. tests/api/test_permissions.py lists every
route with its role and fails on a route it does not know.
"""

from typing import Annotated
from urllib.parse import urlsplit

from fastapi import Depends, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from bibuilder.core.db import get_session
from bibuilder.core.errors import ApiError
from bibuilder.modules.accounts import _sessions
from bibuilder.modules.accounts._models import ROLES, Role, User

Db = Annotated[AsyncSession, Depends(get_session)]


def session_token(request: Request) -> str | None:
    return request.cookies.get(_sessions.COOKIE) or None


async def signed_in(request: Request, db: Db) -> User:
    """Any signed-in user, also one who must still choose a new password."""
    token = session_token(request)
    user = await _sessions.user_for(db, token) if token else None
    if user is None:
        raise ApiError(status.HTTP_401_UNAUTHORIZED, "not_signed_in", "Sign in to continue.")
    return user


async def current_user(user: Annotated[User, Depends(signed_in)]) -> User:
    """A signed-in user who has no temporary password left to change."""
    if user.must_change_password:
        raise ApiError(
            status.HTTP_403_FORBIDDEN,
            "password_change_required",
            "Choose a new password before you continue.",
        )
    return user


class RequireRole:
    """A dependency: the current user, if their role is at least `role`."""

    def __init__(self, role: Role, action: str) -> None:
        self.role = role
        self.action = action
        """What is refused, completing "Your role cannot ...", e.g. "manage users"."""

    async def __call__(self, user: Annotated[User, Depends(current_user)]) -> User:
        if ROLES.index(user.role) < ROLES.index(self.role):
            raise ApiError(
                status.HTTP_403_FORBIDDEN,
                "forbidden",
                f"Your role ({user.role}) cannot {self.action}. Ask an admin if you need to.",
            )
        return user


def require_role(role: Role, action: str = "do this") -> RequireRole:
    return RequireRole(role, action)


WRITE_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})


def _own_origin(request: Request) -> str:
    """The origin the browser used: the proxy forwards the Host header and the scheme."""
    scheme = request.headers.get("x-forwarded-proto", request.url.scheme).lower()
    host = request.headers.get("host", "").lower()
    default_port = {"http": ":80", "https": ":443"}.get(scheme)
    if default_port and host.endswith(default_port):
        host = host.removesuffix(default_port)
    return f"{scheme}://{host}"


def _normalized(origin: str) -> str | None:
    parts = urlsplit(origin.strip().lower())
    if not parts.scheme or not parts.hostname:
        return None
    default = {"http": 80, "https": 443}.get(parts.scheme)
    try:
        port = parts.port
    except ValueError:
        return None
    netloc = parts.hostname if port in (None, default) else f"{parts.hostname}:{port}"
    return f"{parts.scheme}://{netloc}"


async def check_origin(request: Request) -> None:
    """Refuses a request that changes data and comes from another site's page. With the
    `SameSite=Lax` cookie, this is the CSRF protection."""
    if request.method not in WRITE_METHODS:
        return
    origin = request.headers.get("origin")
    if origin is None:
        return
    if _normalized(origin) != _own_origin(request):
        raise ApiError(
            status.HTTP_403_FORBIDDEN,
            "bad_origin",
            "This request came from another site and was refused.",
        )
