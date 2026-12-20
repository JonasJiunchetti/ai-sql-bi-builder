"""F010: Argon2id hashing, rehash and token hashing (foundations Part B)."""

import hashlib

from argon2 import PasswordHasher

from bibuilder.modules.accounts._passwords import hash_password, needs_rehash, verify_password
from bibuilder.modules.accounts._sessions import new_token, token_hash


async def test_hash_and_verify() -> None:
    stored = await hash_password("a long enough password")
    assert stored.startswith("$argon2id$")
    assert "a long enough password" not in stored
    assert await verify_password(stored, "a long enough password")
    assert not await verify_password(stored, "another password!!")


async def test_no_stored_hash_never_verifies() -> None:
    assert not await verify_password(None, "not a real password, only spends the same time")


async def test_a_broken_hash_does_not_verify() -> None:
    assert not await verify_password("not-a-hash", "whatever password")


async def test_outdated_parameters_need_a_rehash() -> None:
    weak = PasswordHasher(time_cost=1, memory_cost=8, parallelism=1).hash("a long enough password")
    assert needs_rehash(weak)
    assert not needs_rehash(await hash_password("a long enough password"))


def test_tokens_are_random_and_256_bits() -> None:
    tokens = {new_token() for _ in range(100)}
    assert len(tokens) == 100
    assert all(len(t) == 43 for t in tokens)  # 32 bytes, URL-safe base64 without padding


def test_only_the_sha256_of_a_token_is_kept() -> None:
    assert token_hash("abc") == hashlib.sha256(b"abc").digest()
