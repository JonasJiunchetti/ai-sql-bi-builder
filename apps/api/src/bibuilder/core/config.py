from functools import lru_cache

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Typed settings read from the environment (see .env.example)."""

    model_config = SettingsConfigDict(extra="ignore")

    app_env: str = "local"

    postgres_user: str
    postgres_password: str
    postgres_db: str
    postgres_host: str = "db"
    postgres_port: int = 5432

    connection_encryption_key: SecretStr = SecretStr("")
    sampledb_reader_password: SecretStr = SecretStr("")

    query_timeout_ms: int = Field(default=15_000, ge=1)
    query_row_limit: int = Field(default=1_000, ge=1)

    def database_url(self, database: str | None = None) -> str:
        name = database or self.postgres_db
        return (
            f"postgresql+psycopg://{self.postgres_user}:{self.postgres_password}"
            f"@{self.postgres_host}:{self.postgres_port}/{name}"
        )


@lru_cache
def get_settings() -> Settings:
    return Settings()  # values come from the environment
