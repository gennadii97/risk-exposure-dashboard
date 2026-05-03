from logging.config import fileConfig

from alembic import context
from sqlalchemy import engine_from_config, pool

from app.config import get_settings

# Alembic читает настройки из alembic.ini
config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# Подставляем URL из нашего Settings — единая точка правды
settings = get_settings()
config.set_main_option("sqlalchemy.url", settings.database_url_sync)

# Импортируем Base и все модели — Alembic увидит таблицы через metadata
from app.database import Base
import app.models  # noqa: F401 — side effect import, регистрирует модели в Base

target_metadata = Base.metadata


def run_migrations_offline() -> None:
    """Генерация SQL без подключения к БД (для review)."""
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Применение миграций с реальным подключением к БД."""
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,  # NullPool — не держим соединение после миграции
    )
    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            compare_type=True,  # отслеживать изменения типов колонок
        )
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()