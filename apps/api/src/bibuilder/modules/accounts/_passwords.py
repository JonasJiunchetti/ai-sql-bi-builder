"""Password hashing with Argon2id (foundations Part B, "Password hashing").

Only this module imports argon2. Hashing is slow on purpose, so it runs in a worker thread.
"""

from functools import lru_cache

from anyio import to_thread
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError

MIN_LENGTH = 12
MAX_LENGTH = 128

_hasher = PasswordHasher()


async def hash_password(password: str) -> str:
    return await to_thread.run_sync(_hasher.hash, password)


@lru_cache
def _dummy_hash() -> str:
    return _hasher.hash("not a real password, only spends the same time")


def _verify(stored: str | None, password: str) -> bool:
    try:
        return _hasher.verify(stored or _dummy_hash(), password) and stored is not None
    except VerifyMismatchError, VerificationError, InvalidHashError:
        return False


async def verify_password(stored: str | None, password: str) -> bool:
    """With no stored hash (unknown email) a dummy one is checked, so both take as long."""
    return await to_thread.run_sync(_verify, stored, password)


def needs_rehash(stored: str) -> bool:
    return _hasher.check_needs_rehash(stored)
