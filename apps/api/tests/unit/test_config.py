import pytest
from pydantic import ValidationError

from bibuilder.core.config import Settings


def test_database_url_uses_psycopg_driver_and_optional_database_override() -> None:
    settings = Settings(
        postgres_user="u",
        postgres_password="p",
        postgres_db="app",
        postgres_host="db",
        postgres_port=5432,
    )

    assert settings.database_url() == "postgresql+psycopg://u:p@db:5432/app"
    assert settings.database_url("other") == "postgresql+psycopg://u:p@db:5432/other"


def _settings(**values: str) -> Settings:
    return Settings(
        postgres_user="u",
        postgres_password="p",
        postgres_db="app",
        **values,  # type: ignore[arg-type]
    )


@pytest.mark.parametrize("app_env", ["local", "test", "ci"])
def test_the_fake_provider_is_allowed_in_local_test_and_ci(app_env: str) -> None:
    settings = _settings(app_env=app_env, llm_provider="fake", llm_fallback_provider="")
    assert settings.llm_provider == "fake"


@pytest.mark.parametrize("app_env", ["production", "staging", ""])
@pytest.mark.parametrize(
    ("variable", "values"),
    [
        ("LLM_PROVIDER", {"llm_provider": "fake"}),
        ("LLM_FALLBACK_PROVIDER", {"llm_fallback_provider": "fake"}),
    ],
)
def test_the_fake_provider_is_refused_elsewhere(
    app_env: str, variable: str, values: dict[str, str]
) -> None:
    with pytest.raises(ValidationError, match=rf"{variable}=fake.*APP_ENV"):
        _settings(app_env=app_env, **values)


def test_real_providers_need_no_particular_environment() -> None:
    assert _settings(app_env="production").llm_provider == "groq"
