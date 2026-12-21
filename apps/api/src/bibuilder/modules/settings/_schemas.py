"""The runtime keys and their typed view (foundations Part B, "Runtime settings")."""

from dataclasses import dataclass
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, SecretStr, StrictInt, StringConstraints

from bibuilder.core.config import LLMProviderName
from bibuilder.modules.llm import ChainConfig

Model = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]

MIN_TIMEOUT_MS, MAX_TIMEOUT_MS = 1_000, 300_000
MIN_ROW_LIMIT, MAX_ROW_LIMIT = 1, 100_000

Group = Literal["ai", "query"]
"""The groups of the Settings page (F016): "AI models" and "Query limits"."""
Source = Literal["database", "env", "default"]


class RuntimeSettings(BaseModel):
    """The only way other modules read these values. The defaults are the code defaults, the
    same as in core/config.py (a test checks they agree)."""

    model_config = ConfigDict(frozen=True)

    llm_provider: LLMProviderName = "groq"
    llm_fallback_provider: LLMProviderName | Literal[""] = "gemini"
    llm_tier: Literal["free", "paid"] = "free"
    groq_api_key: SecretStr = SecretStr("")
    groq_model: Model = "openai/gpt-oss-120b"
    gemini_api_key: SecretStr = SecretStr("")
    gemini_model: Model = "gemini-3.5-flash-lite"
    query_timeout_ms: int = Field(default=15_000, ge=MIN_TIMEOUT_MS, le=MAX_TIMEOUT_MS)
    query_row_limit: int = Field(default=1_000, ge=MIN_ROW_LIMIT, le=MAX_ROW_LIMIT)

    def chain_config(self) -> ChainConfig:
        return ChainConfig(
            provider=self.llm_provider,
            fallback=self.llm_fallback_provider,
            groq_api_key=self.groq_api_key,
            groq_model=self.groq_model,
            gemini_api_key=self.gemini_api_key,
            gemini_model=self.gemini_model,
        )


@dataclass(frozen=True)
class Key:
    name: str
    """As stored and shown, e.g. "llm.groq.model"."""
    field: str
    """The RuntimeSettings field, and in upper case the .env variable."""
    group: Group
    label: str
    secret: bool = False

    @property
    def env_variable(self) -> str:
        return self.field.upper()


KEYS: dict[str, Key] = {
    key.name: key
    for key in (
        Key("llm.provider", "llm_provider", "ai", "Main provider"),
        Key("llm.fallback_provider", "llm_fallback_provider", "ai", "Fallback provider"),
        Key("llm.tier", "llm_tier", "ai", "Plan"),
        Key("llm.groq.api_key", "groq_api_key", "ai", "Groq API key", secret=True),
        Key("llm.groq.model", "groq_model", "ai", "Groq model"),
        Key("llm.gemini.api_key", "gemini_api_key", "ai", "Gemini API key", secret=True),
        Key("llm.gemini.model", "gemini_model", "ai", "Gemini model"),
        Key("query.timeout_ms", "query_timeout_ms", "query", "Query timeout (ms)"),
        Key("query.row_limit", "query_row_limit", "query", "Row limit"),
    )
}

PROVIDER_FIELDS = frozenset({"llm_provider", "llm_fallback_provider"})

BOUNDS: dict[str, tuple[int, int]] = {
    "query_timeout_ms": (MIN_TIMEOUT_MS, MAX_TIMEOUT_MS),
    "query_row_limit": (MIN_ROW_LIMIT, MAX_ROW_LIMIT),
}
"""The whole-number keys and their allowed range, by field."""

Value = Annotated[str, StringConstraints(max_length=1_000)] | StrictInt


class SettingOut(BaseModel):
    """One key on the Settings page. A secret never carries its value: only whether it is set
    and a mask (F016 FR-1)."""

    key: str
    group: Group
    label: str
    secret: bool
    value: str | int | None
    is_set: bool
    mask: str | None
    source: Source
    env_variable: str
    choices: list[str] | None = None
    """The values allowed, for a key with a fixed list; "" is "none"."""
    minimum: int | None = None
    maximum: int | None = None


class SettingList(BaseModel):
    settings: list[SettingOut]


class SettingWrite(BaseModel):
    value: Value


class SettingsCheck(BaseModel):
    """Candidate values for one group, checked and never saved. A secret left out, or empty,
    is checked with the value in use."""

    group: Group
    values: dict[str, Value] = Field(default_factory=dict, max_length=len(KEYS))


class CheckOut(BaseModel):
    label: str
    ok: bool
    message: str


class CheckResult(BaseModel):
    ok: bool
    checks: list[CheckOut]
