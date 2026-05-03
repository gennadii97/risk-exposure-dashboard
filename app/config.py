from pydantic_settings import BaseSettings, SettingsConfigDict
from functools import lru_cache


class Settings(BaseSettings):
    # Pydantic автоматически читает переменные из .env
    # и приводит их к нужным типам (str → int, str → bool)

    # Database
    postgres_host: str = "localhost"
    postgres_port: int = 5432
    postgres_db: str = "risk_dashboard"
    postgres_user: str = "risk_user"
    postgres_password: str = "risk_password"

    # Redis
    redis_host: str = "localhost"
    redis_port: int = 6379
    redis_ttl_seconds: int = 30

    # App
    app_env: str = "development"
    app_debug: bool = True
    log_level: str = "INFO"

    # Price simulator
    price_update_interval_seconds: int = 10

    @property
    def database_url(self) -> str:
        # asyncpg — async драйвер, нужен postgresql+asyncpg://
        return (
            f"postgresql+asyncpg://{self.postgres_user}:{self.postgres_password}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
        )

    @property
    def database_url_sync(self) -> str:
        # Alembic не умеет в async — нужен синхронный URL
        return (
            f"postgresql+psycopg2://{self.postgres_user}:{self.postgres_password}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
        )

    @property
    def redis_url(self) -> str:
        return f"redis://{self.redis_host}:{self.redis_port}"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,     # POSTGRES_HOST и postgres_host — одно и то же
    )


# lru_cache гарантирует что Settings создаётся один раз
# и переиспользуется во всём приложении (паттерн Singleton)
@lru_cache
def get_settings() -> Settings:
    return Settings()