from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

LLMProviderName = Literal["groq", "gemini", "fake"]

FAKE_ALLOWED_ENVS = frozenset({"local", "test", "ci"})


class Settings(BaseSettings):
    """Typed settings read from the environment (see .env.example)."""

    model_config = SettingsConfigDict(extra="ignore")

    app_env: str = "local"

    postgres_user: str
    postgres_password: str
    postgres_db: str
    postgres_host: str = "db"
    postgres_port: int = 5432

    encryption_keys: SecretStr = SecretStr("")
    """Fernet keys separated by commas, newest first (core/crypto.py)."""
    connection_encryption_key: SecretStr = SecretStr("")
    """Deprecated: read as the last decryption key while set."""
    sampledb_reader_password: SecretStr = SecretStr("")

    query_timeout_ms: int = Field(default=15_000, ge=1)
    query_row_limit: int = Field(default=1_000, ge=1)

    llm_provider: LLMProviderName = "groq"
    llm_fallback_provider: LLMProviderName | Literal[""] = "gemini"
    llm_tier: Literal["free", "paid"] = "free"
    groq_api_key: SecretStr = SecretStr("")
    groq_model: str = "openai/gpt-oss-120b"
    gemini_api_key: SecretStr = SecretStr("")
    gemini_model: str = "gemini-3.5-flash-lite"

    session_idle_days: int = Field(default=7, ge=1)
    """A session not used for this long ends."""
    session_max_days: int = Field(default=30, ge=1)
    """A session ends this long after sign-in, used or not."""

    @property
    def cookie_secure(self) -> bool:
        """The session cookie is `Secure` outside the stacks that run on this machine over plain
        HTTP (local, test, ci), as docs/foundations.md §7.1 asks."""
        return self.app_env not in FAKE_ALLOWED_ENVS

    @model_validator(mode="after")
    def _fake_provider_only_outside_production(self) -> Settings:
        if self.app_env not in FAKE_ALLOWED_ENVS:
            for variable, value in (
                ("LLM_PROVIDER", self.llm_provider),
                ("LLM_FALLBACK_PROVIDER", self.llm_fallback_provider),
            ):
                if value == "fake":
                    raise ValueError(
                        f"{variable}=fake is only allowed when APP_ENV is one of "
                        f"{', '.join(sorted(FAKE_ALLOWED_ENVS))} (APP_ENV is {self.app_env!r})."
                    )
        return self

    def database_url(self, database: str | None = None) -> str:
        name = database or self.postgres_db
        return (
            f"postgresql+psycopg://{self.postgres_user}:{self.postgres_password}"
            f"@{self.postgres_host}:{self.postgres_port}/{name}"
        )


@lru_cache
def get_settings() -> Settings:
    return Settings()  # values come from the environment
