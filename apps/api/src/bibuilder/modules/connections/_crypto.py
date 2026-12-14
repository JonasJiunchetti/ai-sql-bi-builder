"""Encryption of stored database passwords."""

from cryptography.fernet import Fernet, InvalidToken
from fastapi import status

from bibuilder.core.config import get_settings
from bibuilder.core.errors import ApiError

_KEY_HELP = (
    "Create one with the command shown in .env.example, put it in .env as "
    "CONNECTION_ENCRYPTION_KEY, then run bin/dev up."
)


def _fernet() -> Fernet:
    key = get_settings().connection_encryption_key.get_secret_value()
    if not key:
        raise ApiError(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "encryption_key_missing",
            f"Connections cannot be saved yet: there is no encryption key. {_KEY_HELP}",
        )
    try:
        return Fernet(key)
    except ValueError:
        raise ApiError(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "encryption_key_invalid",
            f"CONNECTION_ENCRYPTION_KEY is not a valid key. {_KEY_HELP}",
        ) from None


def require_key() -> None:
    """Fail early, before asking a remote database anything."""
    _fernet()


def encrypt(password: str) -> str:
    return _fernet().encrypt(password.encode()).decode()


def decrypt(token: str) -> str:
    try:
        return _fernet().decrypt(token.encode()).decode()
    except InvalidToken:
        raise ApiError(
            status.HTTP_409_CONFLICT,
            "password_unreadable",
            "The encryption key changed after this connection was saved, so its password can no "
            "longer be read. Delete the connection and add it again.",
        ) from None
