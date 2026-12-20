"""F015: the runtime keys, their bounds and the log mask, without a database."""

import ast
import logging
from collections.abc import Iterator
from pathlib import Path

import pytest
from pydantic import SecretStr, ValidationError

from bibuilder.core import redact
from bibuilder.core.config import Settings
from bibuilder.modules.settings import KEYS, RuntimeSettings

SRC = Path(__file__).parents[2] / "src" / "bibuilder"


def test_every_key_names_a_field_and_its_env_variable() -> None:
    assert {key.field for key in KEYS.values()} == set(RuntimeSettings.model_fields)
    for key in KEYS.values():
        assert key.field in Settings.model_fields, key.env_variable
    assert {key.name for key in KEYS.values() if key.secret} == {
        "llm.groq.api_key",
        "llm.gemini.api_key",
    }


def test_the_defaults_match_the_env_defaults() -> None:
    """Without a stored value or a .env line, the app behaves as before F015."""
    for name, field in RuntimeSettings.model_fields.items():
        assert field.default == Settings.model_fields[name].default, name


@pytest.mark.parametrize(
    ("field", "value", "ok"),
    [
        ("query_timeout_ms", 999, False),
        ("query_timeout_ms", 1_000, True),
        ("query_timeout_ms", 300_000, True),
        ("query_timeout_ms", 300_001, False),
        ("query_row_limit", 0, False),
        ("query_row_limit", 1, True),
        ("query_row_limit", 100_000, True),
        ("query_row_limit", 100_001, False),
        ("llm_tier", "gold", False),
        ("llm_provider", "openai", False),
        ("llm_fallback_provider", "", True),
        ("groq_model", "  ", False),
    ],
)
def test_bounds(field: str, value: object, ok: bool) -> None:
    if ok:
        RuntimeSettings.model_validate({field: value})
    else:
        with pytest.raises(ValidationError):
            RuntimeSettings.model_validate({field: value})


@pytest.fixture
def masked() -> Iterator[str]:
    redact.install()
    secret = "gsk_live_0123456789abcdef"
    redact.set_secrets([secret, "abc"])
    yield secret
    redact.set_secrets([])


def test_secret_values_are_masked_in_any_logger(
    masked: str, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.INFO):
        logging.getLogger("httpx").info("GET https://api?key=%s", masked)
        logging.getLogger("other").warning(f"inline {masked}")
        try:
            raise RuntimeError(f"provider said {masked}")
        except RuntimeError:
            logging.getLogger("other").exception("failed")
    assert masked not in caplog.text
    assert caplog.text.count(redact.MASK) == 3


def test_short_values_are_not_masked(masked: str, caplog: pytest.LogCaptureFixture) -> None:
    with caplog.at_level(logging.INFO):
        logging.getLogger("other").info("abc stays")
    assert "abc stays" in caplog.text


def test_the_chain_config_carries_every_llm_value() -> None:
    settings = RuntimeSettings(
        llm_provider="gemini",
        llm_fallback_provider="",
        groq_api_key=SecretStr("g" * 10),
        groq_model="g-model",
        gemini_api_key=SecretStr("m" * 10),
        gemini_model="m-model",
    )
    config = settings.chain_config()
    assert (config.provider, config.fallback, config.groq_model, config.gemini_model) == (
        "gemini",
        "",
        "g-model",
        "m-model",
    )


RUNTIME_FIELDS = set(RuntimeSettings.model_fields)
ALLOWED = {SRC / "core" / "config.py"}


def test_no_module_reads_runtime_keys_from_env_settings() -> None:
    """Only modules/settings reads these from get_settings(); the others get RuntimeSettings."""
    offenders = []
    for path in SRC.rglob("*.py"):
        if path in ALLOWED or (SRC / "modules" / "settings") in path.parents:
            continue
        tree = ast.parse(path.read_text())
        if not any(
            isinstance(node, ast.Name) and node.id == "get_settings" for node in ast.walk(tree)
        ):
            continue
        offenders += [
            f"{path.relative_to(SRC)}:{node.lineno} .{node.attr}"
            for node in ast.walk(tree)
            if isinstance(node, ast.Attribute) and node.attr in RUNTIME_FIELDS
        ]
    assert offenders == []
