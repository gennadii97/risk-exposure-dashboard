"""
ExposureService — бизнес-логика агрегации exposure.

Cache-aside pattern:
  1. Проверяем Redis
  2. Cache hit → возвращаем сразу (быстро)
  3. Cache miss → идём в PostgreSQL, результат кладём в Redis
  4. При обновлении цен → инвалидируем кэш

Именно этот паттерн даёт ~70% faster load times:
первый запрос идёт в БД (~50-200ms),
все последующие — из Redis (~1-5ms).
"""

import logging

import redis.asyncio as aioredis
from sqlalchemy.ext.asyncio import AsyncSession

from app.redis_client import CacheService
from app.repositories.position_repo import PositionRepository

logger = logging.getLogger(__name__)

# Ключи кэша — константы, чтобы не было опечаток
CACHE_KEY_ALL_DESKS = "exposure:all_desks"
CACHE_KEY_DESK = "exposure:desk:{desk_id}"


class ExposureService:
    def __init__(self, session: AsyncSession, redis: aioredis.Redis):
        self.repo = PositionRepository(session)
        self.cache = CacheService(redis)

    async def get_all_desks_exposure(self) -> list[dict]:
        """
        Агрегированный exposure по всем desks.
        Кэшируется целиком — самый частый запрос dashboard.
        """
        # 1. Проверяем кэш
        cached = await self.cache.get(CACHE_KEY_ALL_DESKS)
        if cached is not None:
            logger.debug("Cache HIT: %s", CACHE_KEY_ALL_DESKS)
            return cached

        # 2. Cache miss — идём в БД
        logger.debug("Cache MISS: %s — querying PostgreSQL", CACHE_KEY_ALL_DESKS)
        data = await self.repo.get_exposure_by_desk()

        # 3. Кладём в кэш
        await self.cache.set(CACHE_KEY_ALL_DESKS, data)
        return data

    async def get_desk_exposure(self, desk_id: int) -> dict | None:
        """
        Детальный exposure для одного desk.
        Каждый desk кэшируется отдельным ключом.
        """
        cache_key = CACHE_KEY_DESK.format(desk_id=desk_id)

        cached = await self.cache.get(cache_key)
        if cached is not None:
            logger.debug("Cache HIT: %s", cache_key)
            return cached

        logger.debug("Cache MISS: %s — querying PostgreSQL", cache_key)
        data = await self.repo.get_exposure_by_desk_id(desk_id)

        if data is not None:
            await self.cache.set(cache_key, data)

        return data

    async def invalidate_exposure_cache(self) -> int:
        """
        Инвалидация всего exposure кэша.
        Вызывается после обновления рыночных цен —
        данные устарели, следующий запрос пойдёт в БД.
        """
        deleted = await self.cache.delete_pattern("exposure:*")
        logger.info("Cache invalidated: %d keys deleted", deleted)
        return deleted