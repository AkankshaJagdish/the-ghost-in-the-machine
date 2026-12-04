import os

from alembic import context
from sqlalchemy import pool

from app.db import Base, make_engine

target_metadata = Base.metadata


def _url() -> str:
    return context.config.get_main_option("sqlalchemy.url") or os.environ.get("DATABASE_URL", "sqlite:///./ghost.db")


def run_migrations_online() -> None:
    engine = make_engine(_url())
    with engine.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata, poolclass=pool.NullPool)
        with context.begin_transaction():
            context.run_migrations()


run_migrations_online()
