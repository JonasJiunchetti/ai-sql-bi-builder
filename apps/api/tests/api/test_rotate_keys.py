"""F014: `python -m bibuilder.cli rotate-keys` and `generate-key`."""

import argparse

import pytest
from cryptography.fernet import Fernet
from httpx import AsyncClient
from sqlalchemy import text

from bibuilder import cli
from bibuilder.core import crypto
from bibuilder.core.db import get_engine
from tests.keys import use_keys

pytestmark = pytest.mark.usefixtures("no_connections")

Details = dict[str, object]


def _key() -> str:
    return Fernet.generate_key().decode()


async def _passwords() -> dict[str, str]:
    async with get_engine().connect() as conn:
        rows = await conn.execute(text("SELECT name, password_encrypted FROM connections"))
        return {row.name: row.password_encrypted for row in rows}


async def _save(client: AsyncClient, name: str, details: Details) -> int:
    response = await client.post("/api/connections", json={"name": name, **details})
    assert response.status_code == 201, response.text
    return int(response.json()["id"])


async def _rotate(capsys: pytest.CaptureFixture[str]) -> tuple[int, str, str]:
    """`cli.main` would start its own event loop; the tests already run in one."""
    code = await cli._run(argparse.Namespace(command="rotate-keys"))
    captured = capsys.readouterr()
    return code, captured.out, captured.err


async def test_rotation_moves_every_password_to_the_new_key(
    client: AsyncClient,
    target_database: Details,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    old, new = _key(), _key()
    use_keys(monkeypatch, old)
    first = await _save(client, "Sales", target_database)
    await _save(client, "Finance", target_database)
    use_keys(monkeypatch, new, old)

    code, out, _ = await _rotate(capsys)

    assert code == 0
    assert "2 connection passwords" in out
    assert old not in out and new not in out
    use_keys(monkeypatch, new)  # the old key is removed
    for token in (await _passwords()).values():
        assert crypto.decrypt(token) == target_database["password"]
    assert (await client.get(f"/api/connections/{first}/schema")).status_code == 200


async def test_an_unreadable_password_stops_rotation_and_changes_nothing(
    client: AsyncClient,
    target_database: Details,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    lost, kept, new = _key(), _key(), _key()
    use_keys(monkeypatch, kept)
    await _save(client, "Readable", target_database)
    use_keys(monkeypatch, lost)
    await _save(client, "Lost key", target_database)
    before = await _passwords()
    use_keys(monkeypatch, new, kept)

    code, out, err = await _rotate(capsys)

    assert code == 1
    assert "'Lost key'" in err
    assert "Nothing changed" in err
    assert str(target_database["password"]) not in out + err
    assert await _passwords() == before


async def test_rotation_without_a_key_changes_nothing(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    use_keys(monkeypatch)

    code, _, err = await _rotate(capsys)

    assert code == 1
    assert "ENCRYPTION_KEYS is empty" in err


def test_generate_key_prints_only_a_new_key(capsys: pytest.CaptureFixture[str]) -> None:
    assert cli.main(["generate-key"]) == 0

    printed = capsys.readouterr().out
    assert printed.count("\n") == 1
    Fernet(printed.strip())
