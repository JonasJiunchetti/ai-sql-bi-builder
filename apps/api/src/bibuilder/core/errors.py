"""Error body shared by every endpoint (docs/architecture.md, API conventions)."""

from collections.abc import Mapping

from fastapi import FastAPI, HTTPException, Request, status
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse


class ApiError(HTTPException):
    """Renders as {"detail": {"code", "message"}}. The message is shown to the user as is.

    `extra` adds fields named for the code, such as `dashboards` on `connection_in_use`.
    """

    def __init__(
        self, status_code: int, code: str, message: str, extra: Mapping[str, object] | None = None
    ) -> None:
        super().__init__(status_code, detail={**(extra or {}), "code": code, "message": message})
        self.code = code
        self.message = message


async def _validation_error(_: Request, exc: Exception) -> JSONResponse:
    # FastAPI's default body echoes the input, which can be the whole form including a password.
    assert isinstance(exc, RequestValidationError)
    errors = [{k: e[k] for k in ("type", "loc", "msg") if k in e} for e in exc.errors()]
    return JSONResponse(
        {"detail": jsonable_encoder(errors)}, status_code=status.HTTP_422_UNPROCESSABLE_CONTENT
    )


def install_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(RequestValidationError, _validation_error)
