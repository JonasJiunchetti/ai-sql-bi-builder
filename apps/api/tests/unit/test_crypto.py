"""F014: the key list in core/crypto.py (ENCRYPTION_KEYS, newest first, plus the deprecated key)."""

import pytest
from cryptography.fernet import Fernet

from bibuilder.core import crypto
from tests.keys import use_keys


def _key() -> str:
    return Fernet.generate_key().decode()


def test_the_first_key_encrypts_and_every_key_decrypts(monkeypatch: pytest.MonkeyPatch) -> None:
    old, new = _key(), _key()
    use_keys(monkeypatch, old)
    saved_with_old = crypto.encrypt("s3cret")

    use_keys(monkeypatch, new, old)
    saved_with_new = crypto.encrypt("s3cret")

    assert crypto.decrypt(saved_with_old) == crypto.decrypt(saved_with_new) == "s3cret"
    assert Fernet(new).decrypt(saved_with_new.encode()) == b"s3cret"


def test_spaces_and_empty_items_in_the_list_are_ignored(monkeypatch: pytest.MonkeyPatch) -> None:
    key = _key()
    use_keys(monkeypatch, "", f" {key} ", "")

    assert Fernet(key).decrypt(crypto.encrypt("s3cret").encode()) == b"s3cret"


def test_an_env_from_before_m4_keeps_working(monkeypatch: pytest.MonkeyPatch) -> None:
    legacy = _key()
    use_keys(monkeypatch, legacy=legacy)

    token = crypto.encrypt("s3cret")

    assert Fernet(legacy).decrypt(token.encode()) == b"s3cret"


def test_the_deprecated_key_only_decrypts_once_a_list_is_set(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    legacy, new = _key(), _key()
    use_keys(monkeypatch, legacy=legacy)
    old_token = crypto.encrypt("s3cret")

    use_keys(monkeypatch, new, legacy=legacy)

    assert crypto.decrypt(old_token) == "s3cret"
    assert Fernet(new).decrypt(crypto.encrypt("s3cret").encode()) == b"s3cret"


def test_rotate_encrypts_again_with_the_first_key(monkeypatch: pytest.MonkeyPatch) -> None:
    old, new = _key(), _key()
    use_keys(monkeypatch, old)
    token = crypto.encrypt("s3cret")
    use_keys(monkeypatch, new, old)

    rotated = crypto.rotate(token)

    use_keys(monkeypatch, new)
    assert crypto.decrypt(rotated) == "s3cret"


def test_a_value_no_key_can_read_is_reported(monkeypatch: pytest.MonkeyPatch) -> None:
    use_keys(monkeypatch, _key())
    token = crypto.encrypt("s3cret")
    use_keys(monkeypatch, _key())

    with pytest.raises(crypto.UnreadableError):
        crypto.decrypt(token)
    with pytest.raises(crypto.UnreadableError):
        crypto.rotate(token)


def test_no_key_at_all_is_missing(monkeypatch: pytest.MonkeyPatch) -> None:
    use_keys(monkeypatch)

    with pytest.raises(crypto.KeyMissingError):
        crypto.encrypt("s3cret")


@pytest.mark.parametrize("where", ["list", "legacy"])
def test_an_invalid_key_names_its_variable_but_not_its_value(
    where: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    bad = "not-a-key-but-secret-text"
    if where == "list":
        use_keys(monkeypatch, _key(), bad)
    else:
        use_keys(monkeypatch, _key(), legacy=bad)

    with pytest.raises(crypto.KeyInvalidError) as error:
        crypto.encrypt("s3cret")

    variable = "ENCRYPTION_KEYS" if where == "list" else "CONNECTION_ENCRYPTION_KEY"
    assert error.value.variable == variable
    assert bad not in str(error.value)


def test_generated_keys_are_usable_and_new() -> None:
    first, second = crypto.generate_key(), crypto.generate_key()

    assert first != second
    Fernet(first)
