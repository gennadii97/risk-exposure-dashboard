from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
import redis.asyncio as aioredis

from app.database import get_db
from app.redis_client import get_redis
from app.repositories.market_price_repo import MarketPriceRepository
from app.redis_client import CacheService
from app.schemas.instrument import MarketPriceResponse

router = APIRouter(prefix="/instruments", tags=["Instruments"])

CACHE_KEY_PRICES = "market:latest_prices"


@router.get("/prices", response_model=list[MarketPriceResponse])
async def get_latest_prices(
    session: AsyncSession = Depends(get_db),
    redis: aioredis.Redis = Depends(get_redis),
):
    """
    Последние рыночные цены для всех инструментов.
    Обновляются симулятором каждые 10 секунд.
    """
    cache = CacheService(redis)

    cached = await cache.get(CACHE_KEY_PRICES)
    if cached:
        return [MarketPriceResponse(**item) for item in cached]

    repo = MarketPriceRepository(session)
    prices = await repo.get_latest_prices()

    data = list(prices.values())
    await cache.set(CACHE_KEY_PRICES, data, ttl=10)

    return [MarketPriceResponse(**item) for item in data]