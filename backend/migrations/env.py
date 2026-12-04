from alembic import context
from sqlalchemy import pool

from app.config import database_url_from_env
from app.db import Base, make_engine

target_metadata = Base.metadata


def _url() -> str:
    return context.config.get_main_option("sqlalchemy.url") or database_url_from_env()


def run_migrations_online() -> None:
    engine = make_engine(_url())
    with engine.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata, poolclass=pool.NullPool)
        with context.begin_transaction():
            context.run_migrations()


run_migrations_online()
