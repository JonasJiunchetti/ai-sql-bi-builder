"""The runtime keys and their typed view (foundations Part B, "Runtime settings")."""

from dataclasses import dataclass
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, SecretStr, StringConstraints

from bibuilder.core.config import LLMProviderName
from bibuilder.modules.llm import ChainConfig

Model = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]

MIN_TIMEOUT_MS, MAX_TIMEOUT_MS = 1_000, 300_000
MIN_ROW_LIMIT, MAX_ROW_LIMIT = 1, 100_000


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
    secret: bool = False

    @property
    def env_variable(self) -> str:
        return self.field.upper()


KEYS: dict[str, Key] = {
    key.name: key
    for key in (
        Key("llm.provider", "llm_provider"),
        Key("llm.fallback_provider", "llm_fallback_provider"),
        Key("llm.tier", "llm_tier"),
        Key("llm.groq.api_key", "groq_api_key", secret=True),
        Key("llm.groq.model", "groq_model"),
        Key("llm.gemini.api_key", "gemini_api_key", secret=True),
        Key("llm.gemini.model", "gemini_model"),
        Key("query.timeout_ms", "query_timeout_ms"),
        Key("query.row_limit", "query_row_limit"),
    )
}

PROVIDER_FIELDS = frozenset({"llm_provider", "llm_fallback_provider"})
