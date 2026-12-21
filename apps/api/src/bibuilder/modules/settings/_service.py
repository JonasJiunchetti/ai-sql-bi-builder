"""Runtime settings: the read order database, `.env`, default, and the writes an admin makes.

Every write adds one to the version counter in the same transaction; each request compares the
counter with its cached copy (`_runtime.py`). The audit table never holds a value.
"""

import logging
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any, Literal

from fastapi import status
from pydantic import SecretStr, ValidationError
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from bibuilder.core import crypto
from bibuilder.core.config import FAKE_ALLOWED_ENVS, get_settings
from bibuilder.core.errors import ApiError
from bibuilder.modules import llm
from bibuilder.modules.accounts import User
from bibuilder.modules.settings._models import Action, Setting, SettingAudit, SettingsVersion, Via
from bibuilder.modules.settings._schemas import (
    BOUNDS,
    KEYS,
    PROVIDER_FIELDS,
    CheckOut,
    CheckResult,
    Group,
    Key,
    RuntimeSettings,
    SettingList,
    SettingOut,
    Source,
)

logger = logging.getLogger(__name__)

_warned: set[str] = set()
"""Keys already reported as read from .env by this process."""


class SettingUnreadableError(Exception):
    """A stored secret that no key in ENCRYPTION_KEYS can read."""

    def __init__(self, key: str) -> None:
        super().__init__(key)
        self.key = key


@dataclass(frozen=True)
class Loaded:
    settings: RuntimeSettings
    sources: dict[str, Source]
    """By key name."""
    secrets: list[str] = field(default_factory=list)
    """Every secret value known to this process, for the log mask."""


@dataclass
class Imported:
    copied: list[str] = field(default_factory=list)
    skipped: list[str] = field(default_factory=list)
    """Already stored."""
    invalid: list[str] = field(default_factory=list)
    """Set in .env with a value the app refuses."""


def _key(name: str) -> Key:
    key = KEYS.get(name)
    if key is None:
        raise ApiError(status.HTTP_404_NOT_FOUND, "setting_unknown", f"There is no setting {name}.")
    return key


def _problem(key: Key, value: object) -> tuple[Any, str | None]:
    """The typed value, or a reason that never quotes the value."""
    try:
        typed = getattr(RuntimeSettings.model_validate({key.field: value}), key.field)
    except ValidationError as error:
        if key.field in BOUNDS:
            low, high = BOUNDS[key.field]
            return None, f"it must be a whole number from {low:,} to {high:,}"
        return None, error.errors()[0]["msg"]
    if key.field in PROVIDER_FIELDS and typed == "fake":
        app_env = get_settings().app_env
        if app_env not in FAKE_ALLOWED_ENVS:
            return None, (
                f"The fake provider is only allowed when APP_ENV is one of "
                f"{', '.join(sorted(FAKE_ALLOWED_ENVS))} (APP_ENV is {app_env!r})"
            )
    return typed, None


def _text(value: Any) -> str:
    return value.get_secret_value() if isinstance(value, SecretStr) else str(value)


def _from_database(key: Key, row: Setting) -> Any:
    raw = row.value
    if key.secret:
        try:
            raw = crypto.decrypt(row.value)
        except crypto.UnreadableError, crypto.KeyMissingError, crypto.KeyInvalidError:
            logger.error(
                "Setting %s is stored, but no key in %s can read it. Using the .env value or the "
                "default instead.",
                key.name,
                crypto.KEYS_VARIABLE,
            )
            return None
    typed, problem = _problem(key, raw)
    if problem is not None:
        logger.error(
            "Setting %s holds a stored value the app refuses (%s). Using the .env value or the "
            "default instead.",
            key.name,
            problem,
        )
    return typed


def _from_env(key: Key) -> Any:
    env = get_settings()
    if key.field not in env.model_fields_set:
        return None
    value = getattr(env, key.field)
    if key.secret and not value.get_secret_value():
        return None
    typed, problem = _problem(key, value)
    if problem is not None:
        logger.error(
            "%s in .env holds a value the app refuses (%s). Using the default for %s instead.",
            key.env_variable,
            problem,
            key.name,
        )
        return None
    if key.name not in _warned:
        _warned.add(key.name)
        logger.warning(
            "Setting %s is read from %s in .env. Store it in the app with import-env-settings "
            "(README) so an admin can change it.",
            key.name,
            key.env_variable,
        )
    return typed


async def read_version(session: AsyncSession) -> int:
    version: int = (
        await session.execute(select(SettingsVersion.version).where(SettingsVersion.id == 1))
    ).scalar_one()
    return version


async def load(session: AsyncSession) -> Loaded:
    """Every key from the database, else `.env`, else the default."""
    rows = {row.key: row for row in (await session.scalars(select(Setting))).all()}
    values: dict[str, Any] = {}
    sources: dict[str, Source] = {}
    secrets: list[str] = []
    for key in KEYS.values():
        row = rows.get(key.name)
        stored = _from_database(key, row) if row is not None else None
        env = _from_env(key)
        if key.secret:
            secrets += [_text(v) for v in (stored, env) if v is not None]
        if stored is not None:
            values[key.field], sources[key.name] = stored, "database"
        elif env is not None:
            values[key.field], sources[key.name] = env, "env"
        else:
            sources[key.name] = "default"
    return Loaded(RuntimeSettings.model_validate(values), sources, secrets)


async def get_value(session: AsyncSession, name: str) -> Any:
    """The value in use for one key, typed."""
    key = _key(name)
    return getattr((await load(session)).settings, key.field)


async def _bump(session: AsyncSession) -> None:
    # The row lock also puts concurrent writes in a line until each one commits.
    await session.execute(
        update(SettingsVersion)
        .where(SettingsVersion.id == 1)
        .values(version=SettingsVersion.version + 1)
    )


def _audit(session: AsyncSession, key: Key, action: Action, user_id: int | None, via: Via) -> None:
    session.add(SettingAudit(key=key.name, action=action, changed_by=user_id, via=via))


def _encrypted(plain: str) -> str:
    try:
        return crypto.encrypt(plain)
    except crypto.KeyMissingError:
        raise ApiError(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "encryption_key_missing",
            f"Secrets cannot be saved yet: {crypto.KEYS_VARIABLE} in .env is empty.",
        ) from None
    except crypto.KeyInvalidError as error:
        raise ApiError(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "encryption_key_invalid",
            f"Secrets cannot be saved: {error.variable} holds a value that is not a valid key.",
        ) from None


async def _write(
    session: AsyncSession, key: Key, typed: Any, user_id: int | None, via: Via
) -> Action:
    await _bump(session)
    plain = _text(typed)
    value = _encrypted(plain) if key.secret else plain
    row = await session.get(Setting, key.name, with_for_update=True)
    action: Action = "created" if row is None else "updated"
    if row is None:
        session.add(Setting(key=key.name, value=value, is_secret=key.secret, updated_by=user_id))
    else:
        row.value, row.is_secret, row.updated_by = value, key.secret, user_id
        row.updated_at = datetime.now(UTC)
    _audit(session, key, action, user_id, via)
    return action


def _invalid(key: Key, problem: str) -> ApiError:
    return ApiError(
        status.HTTP_422_UNPROCESSABLE_CONTENT,
        "setting_invalid",
        f"{key.name} was not saved: {problem}.",
    )


async def set_value(
    session: AsyncSession, name: str, value: str, user: User | None, via: Via = "app"
) -> Action:
    """Stores one key (encrypted when secret), with an audit row, and commits."""
    key = _key(name)
    typed, problem = _problem(key, value)
    if problem is None and key.secret and not _text(typed):
        problem = "the value is empty. Remove the setting instead"
    if problem is not None:
        raise _invalid(key, problem)
    action = await _write(session, key, typed, user.id if user else None, via)
    await session.commit()
    return action


async def delete_value(session: AsyncSession, name: str, user: User | None) -> bool:
    """Removes the stored value, so the key returns to `.env` or its default. False when
    nothing was stored."""
    key = _key(name)
    row = await session.get(Setting, key.name, with_for_update=True)
    if row is None:
        return False
    await _bump(session)
    await session.delete(row)
    _audit(session, key, "deleted", user.id if user else None, "app")
    await session.commit()
    return True


async def import_env(session: AsyncSession) -> Imported:
    """Copies the runtime values set in `.env` that are not stored yet, in one transaction."""
    env = get_settings()
    stored = set((await session.scalars(select(Setting.key).with_for_update())).all())
    result = Imported()
    for key in KEYS.values():
        if key.field not in env.model_fields_set:
            continue
        value = getattr(env, key.field)
        if key.secret and not _text(value):
            continue
        if key.name in stored:
            result.skipped.append(key.name)
            continue
        typed, problem = _problem(key, value)
        if problem is not None:
            logger.error("%s in .env was not copied: %s.", key.env_variable, problem)
            result.invalid.append(key.name)
            continue
        await _write(session, key, typed, None, "import")
        result.copied.append(key.name)
    await session.commit()
    return result


async def rotate_secrets(session: AsyncSession) -> int:
    """Encrypts every stored secret again with the first key. The caller commits."""
    rows = (await session.scalars(select(Setting).where(Setting.is_secret).with_for_update())).all()
    for row in rows:
        try:
            row.value = crypto.rotate(row.value)
        except crypto.UnreadableError:
            raise SettingUnreadableError(row.key) from None
    await session.flush()
    return len(rows)


# The Settings page (F016).

PROVIDERS: tuple[Literal["groq", "gemini"], ...] = ("groq", "gemini")
_PROVIDER_LABELS = {"groq": "Groq", "gemini": "Gemini"}


def _fake_allowed() -> bool:
    return get_settings().app_env in FAKE_ALLOWED_ENVS


def mask(secret: str) -> str:
    """Enough to recognise a key, never enough to use it."""
    return f"{secret[:4]}...{secret[-4:]}" if len(secret) >= 12 else "..."


def _choices(key: Key) -> list[str] | None:
    providers: list[str] = [*PROVIDERS, "fake"] if _fake_allowed() else [*PROVIDERS]
    if key.field == "llm_provider":
        return providers
    if key.field == "llm_fallback_provider":
        return ["", *providers]
    if key.field == "llm_tier":
        return ["free", "paid"]
    return None


def _out(key: Key, loaded: Loaded) -> SettingOut:
    value = getattr(loaded.settings, key.field)
    text = _text(value)
    low, high = BOUNDS.get(key.field, (None, None))
    return SettingOut(
        key=key.name,
        group=key.group,
        label=key.label,
        secret=key.secret,
        value=None if key.secret else value,
        is_set=bool(text),
        mask=mask(text) if key.secret and text else None,
        source=loaded.sources[key.name],
        env_variable=key.env_variable,
        choices=_choices(key),
        minimum=low,
        maximum=high,
    )


async def list_settings(session: AsyncSession) -> SettingList:
    loaded = await load(session)
    return SettingList(settings=[_out(key, loaded) for key in KEYS.values()])


async def _one(session: AsyncSession, key: Key) -> SettingOut:
    return _out(key, await load(session))


def _checked_providers(fields: set[str], candidate: RuntimeSettings) -> list[str]:
    """The providers a change reaches: the ones whose key or model changed, and the ones a
    provider choice selects. The fake provider is never called."""
    chosen: set[str] = set()
    if fields & PROVIDER_FIELDS:
        chosen = {candidate.llm_provider, candidate.llm_fallback_provider}
    return [
        name
        for name in PROVIDERS
        if name in chosen or {f"{name}_api_key", f"{name}_model"} & fields
    ]


async def _check(name: str, candidate: RuntimeSettings) -> str | None:
    """None when the provider accepts the key and model, else the reason."""
    provider: Literal["groq", "gemini"] = "groq" if name == "groq" else "gemini"
    try:
        await llm.check_provider(
            provider,
            getattr(candidate, f"{provider}_api_key"),
            getattr(candidate, f"{provider}_model"),
        )
    except llm.LLMError as error:
        return str(error)
    return None


async def save(session: AsyncSession, name: str, value: str | int, user: User) -> SettingOut:
    """Checks the value (and, for a provider value, the provider itself), then stores it. A
    failed check stores nothing (F016 FR-4)."""
    key = _key(name)
    typed, problem = _problem(key, value)
    if problem is not None:
        raise _invalid(key, problem)
    candidate = (await load(session)).settings.model_copy(update={key.field: typed})
    for provider in _checked_providers({key.field}, candidate):
        reason = await _check(provider, candidate)
        if reason is not None:
            raise ApiError(
                status.HTTP_422_UNPROCESSABLE_CONTENT,
                "provider_check_failed",
                f"{key.label} was not saved. {reason}",
            )
    await set_value(session, name, _text(typed), user)
    return await _one(session, key)


async def reset(session: AsyncSession, name: str, user: User) -> SettingOut:
    """Back to the `.env` value or the default."""
    key = _key(name)
    await delete_value(session, name, user)
    return await _one(session, key)


async def check_group(
    session: AsyncSession, group: Group, values: dict[str, str | int]
) -> CheckResult:
    """Checks candidate values without saving anything (F016 FR-3)."""
    checks: list[CheckOut] = []
    updates: dict[str, Any] = {}
    for name, raw in values.items():
        key = _key(name)
        if key.group != group:
            raise _invalid(key, f"it is not in the group {group}")
        if key.secret and raw == "":
            continue
        typed, problem = _problem(key, raw)
        if problem is None:
            updates[key.field] = typed
        else:
            message = f"{problem[0].upper()}{problem[1:]}."
            checks.append(CheckOut(label=key.label, ok=False, message=message))
    candidate = (await load(session)).settings.model_copy(update=updates)
    if group == "ai":
        fields = set(updates) | PROVIDER_FIELDS
        for provider in _checked_providers(fields, candidate):
            reason = await _check(provider, candidate)
            label = _PROVIDER_LABELS[provider]
            model = getattr(candidate, f"{provider}_model")
            message = reason or f"{label} accepted the key and the model {model}."
            checks.append(CheckOut(label=label, ok=reason is None, message=message))
        if not checks:
            checks.append(
                CheckOut(label="Providers", ok=True, message="The fake provider needs no check.")
            )
    elif not checks:
        checks.append(
            CheckOut(label="Query limits", ok=True, message="The values are within range.")
        )
    return CheckResult(ok=all(check.ok for check in checks), checks=checks)
