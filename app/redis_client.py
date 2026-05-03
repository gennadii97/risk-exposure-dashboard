import json
from typing import Any

import redis.asyncio as aioredis

from app.config import get_settings

settings = get_settings()

# Глобальный пул соединений с Redis.
# decode_responses=True: Redis возвращает str, не bytes
redis_pool = aioredis.ConnectionPool.from_url(
    settings.redis_url,
    decode_responses=True,
    max_connections=20,
)


def get_redis() -> aioredis.Redis:
    """Dependency для FastAPI. Возвращает Redis клиент из пула."""
    return aioredis.Redis(connection_pool=redis_pool)


class CacheService:
    """
    Обёртка над Redis с удобными методами для работы с кэшем.
    Реализует паттерн cache-aside:
      1. Проверяем кэш
      2. При miss — идём в БД
      3. Результат сохраняем в кэш с TTL
    """

    def __init__(self, redis: aioredis.Redis):
        self.redis = redis
        self.ttl = settings.redis_ttl_seconds

    async def get(self, key: str) -> Any | None:
        """Достать значение из кэша. Возвращает None при отсутствии."""
        value = await self.redis.get(key)
        if value is None:
            return None
        return json.loads(value)

    async def set(self, key: str, value: Any, ttl: int | None = None) -> None:
        """Сохранить значение в кэш. TTL в секундах."""
        await self.redis.set(
            key,
            json.dumps(value, default=str),  # default=str — для Decimal, datetime
            ex=ttl or self.ttl,
        )

    async def delete(self, key: str) -> None:
        """Удалить ключ из кэша (инвалидация)."""
        await self.redis.delete(key)

    async def delete_pattern(self, pattern: str) -> int:
        """
        Удалить все ключи по паттерну, например 'exposure:*'.
        Возвращает количество удалённых ключей.
        """
        keys = await self.redis.keys(pattern)
        if not keys:
            return 0
        return await self.redis.delete(*keys)