"""Alembic-окружение: SQLite (синхронно) и PostgreSQL (асинхронно)."""
import asyncio
from logging.config import fileConfig

from alembic import context
from sqlalchemy import engine_from_config, pool
from sqlalchemy.ext.asyncio import async_engine_from_config

from app.config import settings
from app.db.base import Base
import app.models  # noqa: F401 — регистрирует все таблицы в metadata

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

url = settings.db_path_or_url.replace("%", "%%")
is_async = url.startswith("postgresql")
if url.startswith("sqlite+aiosqlite"):
    url = url.replace("sqlite+aiosqlite", "sqlite", 1)
config.set_main_option("sqlalchemy.url", url)
target_metadata = Base.metadata


def do_run_migrations(connection) -> None:
    """Выполняет миграции внутри транзакции подключения."""
    context.configure(connection=connection, target_metadata=target_metadata,
                      compare_type=True, render_as_batch=url.startswith("sqlite"))
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_offline() -> None:
    """Генерация SQL без подключения к БД."""
    context.configure(url=url, target_metadata=target_metadata, literal_binds=True,
                      dialect_opts={"paramstyle": "named"})
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Применение миграций к живой БД."""
    section = config.get_section(config.config_ini_section, {})
    if is_async:
        async def _run():
            engine = async_engine_from_config(section, prefix="sqlalchemy.", poolclass=pool.NullPool)
            async with engine.connect() as connection:
                await connection.run_sync(do_run_migrations)
            await engine.dispose()
        asyncio.run(_run())
    else:
        engine = engine_from_config(section, prefix="sqlalchemy.", poolclass=pool.NullPool)
        with engine.connect() as connection:
            do_run_migrations(connection)
        engine.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
