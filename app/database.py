from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase

from app.config import get_settings

settings = get_settings()

# Движок — это пул соединений с БД.
# pool_size=10: держим 10 соединений открытыми (не пересоздаём на каждый запрос)
# max_overflow=20: при пике можно открыть ещё 20 временных соединений
# echo=False в production — иначе каждый SQL запрос будет в логах
engine = create_async_engine(
    settings.database_url,
    pool_size=10,
    max_overflow=20,
    echo=settings.app_debug,
)

# Фабрика сессий. Каждый HTTP запрос получает свою сессию.
# expire_on_commit=False: объекты остаются доступными после commit
# (важно для async — иначе lazy loading сломается)
AsyncSessionFactory = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


# Base — от него наследуются все ORM-модели
class Base(DeclarativeBase):
    pass


# Dependency для FastAPI — каждый endpoint получает сессию через DI
# yield гарантирует что сессия закроется даже при исключении
async def get_db() -> AsyncSession:
    async with AsyncSessionFactory() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise