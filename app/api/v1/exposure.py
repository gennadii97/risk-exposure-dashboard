"""
Главные endpoints dashboard — агрегация risk exposure.
"""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
import redis.asyncio as aioredis

from app.database import get_db
from app.redis_client import get_redis
from app.schemas.exposure import (
    AllDesksExposureResponse,
    CacheInvalidationResponse,
    DeskExposureDetail,
    DeskExposureSummary,
)
from app.services.exposure_service import ExposureService

router = APIRouter(prefix="/exposure", tags=["Exposure"])


@router.get("/desks", response_model=AllDesksExposureResponse)
async def get_all_desks_exposure(
    session: AsyncSession = Depends(get_db),
    redis: aioredis.Redis = Depends(get_redis),
):
    """
    Агрегированный risk exposure по всем trading desks.
    Результат кэшируется в Redis на 30 секунд.
    """
    service = ExposureService(session, redis)

    # Проверяем есть ли данные в кэше
    from app.services.exposure_service import CACHE_KEY_ALL_DESKS
    cached_raw = await service.cache.get(CACHE_KEY_ALL_DESKS)
    is_cached = cached_raw is not None

    data = await service.get_all_desks_exposure()

    desks = [DeskExposureSummary(**d) for d in data]
    breached = sum(1 for d in desks if d.total_exposure > d.risk_limit)

    return AllDesksExposureResponse(
        desks=desks,
        total_desks=len(desks),
        breached_desks=breached,
        cached=is_cached,
    )


@router.get("/desks/{desk_id}", response_model=DeskExposureDetail)
async def get_desk_exposure(
    desk_id: int,
    session: AsyncSession = Depends(get_db),
    redis: aioredis.Redis = Depends(get_redis),
):
    """
    Детальный exposure для одного trading desk с позициями.
    """
    service = ExposureService(session, redis)
    data = await service.get_desk_exposure(desk_id)

    if data is None:
        raise HTTPException(status_code=404, detail=f"Desk {desk_id} not found")

    return DeskExposureDetail(**data)


@router.post("/cache/invalidate", response_model=CacheInvalidationResponse)
async def invalidate_cache(
    redis: aioredis.Redis = Depends(get_redis),
    session: AsyncSession = Depends(get_db),
):
    """
    Принудительная инвалидация кэша.
    Полезно для отладки или после ручного обновления данных.
    """
    service = ExposureService(session, redis)
    deleted = await service.invalidate_exposure_cache()
    return CacheInvalidationResponse(
        keys_deleted=deleted,
        message=f"Invalidated {deleted} cache keys",
    )