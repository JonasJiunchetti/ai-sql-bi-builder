import pytest
from cryptography.fernet import Fernet

from bibuilder.core.errors import ApiError
from bibuilder.modules.connections._crypto import decrypt, encrypt
from tests.keys import use_keys


def _use_key(monkeypatch: pytest.MonkeyPatch, key: str) -> None:
    use_keys(monkeypatch, *([key] if key else []))


def test_round_trip_does_not_store_the_plain_password(encryption_key: str) -> None:
    token = encrypt("s3cret ção")

    assert "s3cret" not in token
    assert decrypt(token) == "s3cret ção"


def test_another_key_asks_to_add_the_connection_again(
    encryption_key: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    token = encrypt("s3cret")
    _use_key(monkeypatch, Fernet.generate_key().decode())

    with pytest.raises(ApiError) as error:
        decrypt(token)

    assert error.value.code == "password_unreadable"
    assert "Delete the connection and add it again" in error.value.message


@pytest.mark.parametrize(
    ("key", "code"), [("", "encryption_key_missing"), ("not-a-key", "encryption_key_invalid")]
)
def test_unusable_key_explains_how_to_create_one(
    key: str, code: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    _use_key(monkeypatch, key)

    with pytest.raises(ApiError) as error:
        encrypt("s3cret")

    assert error.value.code == code
    assert ".env.example" in error.value.message
    assert "ENCRYPTION_KEYS" in error.value.message
    if key:
        assert key not in error.value.message
