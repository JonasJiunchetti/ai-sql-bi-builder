"""Encryption keys for a test: whatever .env holds is replaced for its length."""

import pytest
from pydantic import SecretStr

from bibuilder.core.config import get_settings


def use_keys(monkeypatch: pytest.MonkeyPatch, *keys: str, legacy: str = "") -> None:
    """`keys` become ENCRYPTION_KEYS (first one encrypts); `legacy` is CONNECTION_ENCRYPTION_KEY."""
    settings = get_settings()
    monkeypatch.setattr(settings, "encryption_keys", SecretStr(",".join(keys)))
    monkeypatch.setattr(settings, "connection_encryption_key", SecretStr(legacy))
