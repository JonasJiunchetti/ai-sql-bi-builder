from logging.config import fileConfig

from alembic import context
from sqlalchemy import create_engine, pool

import bibuilder.modules.accounts
import bibuilder.modules.connections
import bibuilder.modules.dashboards
import bibuilder.modules.settings  # noqa: F401
from bibuilder.core.config import get_settings
from bibuilder.core.db import Base

config = context.config
if config.config_file_name is not None:
    # The tests run migrations in their own process and still need the app's loggers.
    fileConfig(config.config_file_name, disable_existing_loggers=False)

target_metadata = Base.metadata


def database_url() -> str:
    # Tests pass an explicit URL (test database); otherwise use the app settings.
    url = config.get_main_option("sqlalchemy.url")
    return url or get_settings().database_url()


def run_migrations_offline() -> None:
    context.configure(url=database_url(), target_metadata=target_metadata, literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    engine = create_engine(database_url(), poolclass=pool.NullPool)
    with engine.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
