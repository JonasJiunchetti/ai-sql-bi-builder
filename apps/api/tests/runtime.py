"""Runtime settings in tests: store them as an admin would, or hand a route a fixed Runtime."""

from collections.abc import Callable
from typing import Any

import pytest
from sqlalchemy import text

from bibuilder.core.config import get_settings
from bibuilder.core.db import get_engine, get_sessionmaker
from bibuilder.modules.llm import LLMProvider, ProviderChain
from bibuilder.modules.settings import KEYS, Runtime, RuntimeSettings, set_value


async def store(key: str, value: str) -> None:
    """Saves a setting through the service, as the Settings page will (F016)."""
    async with get_sessionmaker()() as session:
        await set_value(session, key, value, None)


async def clear_settings() -> None:
    async with get_engine().begin() as conn:
        await conn.execute(text("DELETE FROM settings"))
        await conn.execute(text("DELETE FROM settings_audit"))


def fixed_runtime(provider: LLMProvider, values: dict[str, Any]) -> Callable[[], Runtime]:
    """A `current_runtime` override. `values` is read on every request, so a test may change it."""
    return lambda: Runtime(RuntimeSettings.model_validate(values), ProviderChain(provider))


def no_env(monkeypatch: pytest.MonkeyPatch) -> None:
    """As if .env set none of the runtime variables."""
    settings = get_settings()
    fields = {key.field for key in KEYS.values()}
    monkeypatch.setattr(settings, "__pydantic_fields_set__", settings.model_fields_set - fields)


def env(monkeypatch: pytest.MonkeyPatch, **values: Any) -> None:
    """As if .env set these runtime variables (by RuntimeSettings field name)."""
    for name, value in values.items():
        monkeypatch.setattr(get_settings(), name, value)
