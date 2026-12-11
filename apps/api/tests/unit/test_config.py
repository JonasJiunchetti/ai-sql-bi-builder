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
