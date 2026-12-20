from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response, status

from bibuilder.core.config import get_settings
from bibuilder.modules.accounts import _service, _sessions
from bibuilder.modules.accounts._deps import Db, session_token, signed_in
from bibuilder.modules.accounts._models import User
from bibuilder.modules.accounts._schemas import LoginRequest, Me, PasswordChange

router = APIRouter(prefix="/auth", tags=["auth"])

SignedIn = Annotated[User, Depends(signed_in)]


def _set_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        _sessions.COOKIE,
        token,
        max_age=int(_sessions.max_age().total_seconds()),
        path="/",
        httponly=True,
        samesite="lax",
        secure=get_settings().cookie_secure,
    )


def _clear_cookie(response: Response) -> None:
    response.delete_cookie(
        _sessions.COOKIE,
        path="/",
        httponly=True,
        samesite="lax",
        secure=get_settings().cookie_secure,
    )


@router.post("/login")
async def login(data: LoginRequest, request: Request, response: Response, db: Db) -> Me:
    """Open: no session needed. The same refusal whether or not the email exists."""
    user, token = await _service.sign_in(db, data.email, data.password)
    if old := session_token(request):
        # The browser was signed in already (maybe as someone else): that session ends.
        await _sessions.end(db, old)
        await db.commit()
    _set_cookie(response, token)
    return Me.model_validate(user)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(request: Request, response: Response, db: Db, _: SignedIn) -> None:
    token = session_token(request)
    assert token is not None
    await _sessions.end(db, token)
    await db.commit()
    _clear_cookie(response)


@router.get("/me")
async def me(user: SignedIn) -> Me:
    return Me.model_validate(user)


@router.post("/password", status_code=status.HTTP_204_NO_CONTENT)
async def change_password(data: PasswordChange, request: Request, db: Db, user: SignedIn) -> None:
    """Asks for the current password; the user's other sessions end."""
    token = session_token(request)
    assert token is not None
    await _service.change_password(db, user.id, token, data.current_password, data.new_password)
