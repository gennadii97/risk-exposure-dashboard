"""
Price Simulator — имитирует market data feed.

В реальной системе здесь был бы WebSocket к Bloomberg/Reuters.
Мы симулируем случайные движения цен (random walk).

Запускается как asyncio task при старте приложения.
При обновлении цен инвалидирует Redis кэш — следующий
запрос к /exposure пойдёт в БД за свежими данными.
"""

import asyncio
import logging
import random
from decimal import Decimal, ROUND_UP

import redis.asyncio as aioredis

from app.config import get_settings
from app.database import AsyncSessionFactory
from app.repositories.market_price_repo import MarketPriceRepository
from app.redis_client import CacheService

logger = logging.getLogger(__name__)
settings = get_settings()


async def simulate_price_update(redis: aioredis.Redis) -> None:
    """
    Один цикл обновления цен:
    1. Получить все инструменты и их последние цены
    2. Применить случайное изменение ±0.3%
    3. Записать новые цены в БД
    4. Инвалидировать кэш
    """
    async with AsyncSessionFactory() as session:
        repo = MarketPriceRepository(session)
        cache = CacheService(redis)

        # Получаем последние цены для всех инструментов
        latest_prices = await repo.get_latest_prices()

        if not latest_prices:
            logger.warning("No instruments found, skipping price update")
            return

        updated_count = 0
        for instrument_id, price_data in latest_prices.items():
            current_price = Decimal(price_data["price"])

            # Random walk: ±0.3% от текущей цены
            # uniform(-0.003, 0.003) — равномерное распределение
            change_pct = Decimal(str(random.uniform(-0.003, 0.003)))
            new_price = current_price * (1 + change_pct)

            # Цена не может быть отрицательной или нулевой
            new_price = max(new_price, Decimal("0.0001"))
            new_price = new_price.quantize(Decimal("0.000001"), rounding=ROUND_UP)

            # % изменения для записи
            price_change_pct = (change_pct * 100).quantize(
                Decimal("0.0001"), rounding=ROUND_UP
            )

            await repo.create_price(
                instrument_id=instrument_id,
                price=new_price,
                price_change_pct=price_change_pct,
            )
            updated_count += 1

        await session.commit()

        # Инвалидируем кэш — данные устарели
        deleted = await cache.delete_pattern("exposure:*")
        logger.info(
            "Price update complete: %d instruments updated, %d cache keys invalidated",
            updated_count,
            deleted,
        )


async def run_price_simulator(redis: aioredis.Redis) -> None:
    """
    Бесконечный цикл симулятора.
    Запускается один раз при старте приложения через asyncio.create_task().
    """
    interval = settings.price_update_interval_seconds
    logger.info("Price simulator started (interval: %ds)", interval)

    while True:
        try:
            await simulate_price_update(redis)
        except Exception:
            # Не падаем при ошибке — логируем и продолжаем
            logger.exception("Price simulator error")
        await asyncio.sleep(interval)