"""Encryption of stored database passwords, through core.crypto, with the connections messages."""

from collections.abc import Callable

from fastapi import status

from bibuilder.core import crypto
from bibuilder.core.errors import ApiError

_KEY_HELP = (
    "Create one with the command shown in .env.example, put it first in ENCRYPTION_KEYS in .env, "
    "then run bin/dev up."
)


def _keyed[T](action: Callable[[], T]) -> T:
    try:
        return action()
    except crypto.KeyMissingError:
        raise ApiError(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "encryption_key_missing",
            f"Connections cannot be saved yet: there is no encryption key. {_KEY_HELP}",
        ) from None
    except crypto.KeyInvalidError as error:
        raise ApiError(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "encryption_key_invalid",
            f"{error.variable} holds a value that is not a valid key. {_KEY_HELP}",
        ) from None


def require_key() -> None:
    """Fail early, before asking a remote database anything."""
    _keyed(crypto.require_key)


def encrypt(password: str) -> str:
    return _keyed(lambda: crypto.encrypt(password))


def decrypt(token: str) -> str:
    try:
        return _keyed(lambda: crypto.decrypt(token))
    except crypto.UnreadableError:
        raise ApiError(
            status.HTTP_409_CONFLICT,
            "password_unreadable",
            "The encryption key changed after this connection was saved, so its password can no "
            "longer be read. Delete the connection and add it again.",
        ) from None
