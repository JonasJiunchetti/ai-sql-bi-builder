"""Encryption of every stored secret, with a list of keys (docs/foundations.md Part B,
"Encryption key list and rotation").

`ENCRYPTION_KEYS` holds Fernet keys separated by commas, newest first: the first one encrypts and
every one decrypts. The deprecated `CONNECTION_ENCRYPTION_KEY`, while set, is read as the last key.
Errors name the variable, never a key. Modules turn them into their own messages.
"""

from dataclasses import dataclass

from cryptography.fernet import Fernet, InvalidToken, MultiFernet

from bibuilder.core.config import get_settings

KEYS_VARIABLE = "ENCRYPTION_KEYS"
LEGACY_VARIABLE = "CONNECTION_ENCRYPTION_KEY"


class KeyMissingError(Exception):
    """No key is set."""


class KeyInvalidError(Exception):
    """A listed key is not a Fernet key."""

    def __init__(self, variable: str) -> None:
        super().__init__(f"{variable} holds a value that is not a valid key.")
        self.variable = variable


class UnreadableError(Exception):
    """No listed key can decrypt the value."""


@dataclass(frozen=True)
class _Key:
    variable: str
    value: str


def _keys() -> list[_Key]:
    settings = get_settings()
    listed = settings.encryption_keys.get_secret_value().split(",")
    keys = [_Key(KEYS_VARIABLE, key.strip()) for key in listed if key.strip()]
    legacy = settings.connection_encryption_key.get_secret_value().strip()
    if legacy and legacy not in {key.value for key in keys}:
        keys.append(_Key(LEGACY_VARIABLE, legacy))
    return keys


def _fernet(key: _Key) -> Fernet:
    try:
        return Fernet(key.value)
    except ValueError:
        raise KeyInvalidError(key.variable) from None


def _multi() -> MultiFernet:
    keys = _keys()
    if not keys:
        raise KeyMissingError
    return MultiFernet([_fernet(key) for key in keys])


def require_key() -> None:
    """Fail early, before doing work whose result must be encrypted."""
    _multi()


def encrypt(plain: str) -> str:
    return _multi().encrypt(plain.encode()).decode()


def decrypt(token: str) -> str:
    try:
        return _multi().decrypt(token.encode()).decode()
    except InvalidToken:
        raise UnreadableError from None


def rotate(token: str) -> str:
    """The same value, encrypted again with the first key."""
    try:
        return _multi().rotate(token.encode()).decode()
    except InvalidToken:
        raise UnreadableError from None


def generate_key() -> str:
    return Fernet.generate_key().decode()
