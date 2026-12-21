"""F015: `python -m bibuilder.cli import-env-settings`, and rotate-keys over stored secrets."""

import argparse
from typing import Any

import pytest
from cryptography.fernet import Fernet
from pydantic import SecretStr
from sqlalchemy import text

from bibuilder import cli
from bibuilder.core import crypto
from bibuilder.core.db import get_engine
from bibuilder.modules.settings import _service as service
from tests.keys import use_keys
from tests.runtime import env, no_env, store

pytestmark = pytest.mark.usefixtures("no_settings", "encryption_key")

SECRET = "gsk_import_0123456789abcdef"


@pytest.fixture(autouse=True)
def fresh(monkeypatch: pytest.MonkeyPatch) -> None:
    no_env(monkeypatch)
    monkeypatch.setattr(service, "_warned", set())


async def _cli(command: str, capsys: pytest.CaptureFixture[str]) -> tuple[int, str, str]:
    """`cli.main` would start its own event loop; the tests already run in one."""
    code = await cli._run(argparse.Namespace(command=command))
    captured = capsys.readouterr()
    return code, captured.out, captured.err


async def _rows(sql: str) -> list[Any]:
    async with get_engine().connect() as conn:
        return [tuple(row) for row in await conn.execute(text(sql))]


async def test_import_copies_skips_stored_keys_and_reruns_as_a_no_op(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    await store("llm.tier", "paid")
    env(
        monkeypatch,
        llm_tier="free",
        groq_api_key=SecretStr(SECRET),
        query_row_limit=250,
        gemini_api_key=SecretStr(""),  # set but empty: nothing to copy
    )

    code, out, _ = await _cli("import-env-settings", capsys)

    assert code == 0
    assert "Copied from .env: llm.groq.api_key, query.row_limit." in out
    assert "Skipped, already stored: llm.tier." in out
    assert SECRET not in out
    stored = dict(await _rows("SELECT key, value FROM settings"))
    assert stored["llm.tier"] == "paid"
    assert stored["query.row_limit"] == "250"
    assert crypto.decrypt(stored["llm.groq.api_key"]) == SECRET
    imported = await _rows(
        "SELECT key, action, via, changed_by FROM settings_audit WHERE via = 'import' ORDER BY key"
    )
    assert imported == [
        ("llm.groq.api_key", "created", "import", None),
        ("query.row_limit", "created", "import", None),
    ]

    code, out, _ = await _cli("import-env-settings", capsys)
    assert code == 0
    assert "Copied from .env: none." in out
    assert len(await _rows("SELECT id FROM settings_audit")) == 3


async def test_import_reports_values_the_app_refuses(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    env(monkeypatch, query_timeout_ms=500)  # below the 1 second minimum
    code, out, _ = await _cli("import-env-settings", capsys)
    assert code == 0
    assert "Not copied, refused (see the log): query.timeout_ms." in out
    assert await _rows("SELECT key FROM settings") == []


async def test_rotate_keys_encrypts_stored_secrets_again(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    old, new = Fernet.generate_key().decode(), Fernet.generate_key().decode()
    use_keys(monkeypatch, old)
    await store("llm.groq.api_key", SECRET)
    await store("query.row_limit", "9")
    use_keys(monkeypatch, new, old)

    code, out, _ = await _cli("rotate-keys", capsys)

    assert code == 0
    assert "1 setting secrets" in out
    use_keys(monkeypatch, new)
    [(token,)] = await _rows("SELECT value FROM settings WHERE is_secret")
    assert crypto.decrypt(token) == SECRET


async def test_rotate_keys_stops_on_an_unreadable_setting(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    use_keys(monkeypatch, Fernet.generate_key().decode())
    await store("llm.gemini.api_key", SECRET)
    before = await _rows("SELECT value FROM settings")
    use_keys(monkeypatch, Fernet.generate_key().decode())

    code, _, err = await _cli("rotate-keys", capsys)

    assert code == 1
    assert "llm.gemini.api_key" in err and "Nothing changed" in err
    assert await _rows("SELECT value FROM settings") == before
