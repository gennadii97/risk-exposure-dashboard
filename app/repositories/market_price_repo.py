"""
Repository для работы с рыночными ценами.
Отвечает за чтение актуальных цен и запись новых при обновлении симулятора.
"""

import logging
from decimal import Decimal

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.instrument import Instrument
from app.models.market_price import MarketPrice

logger = logging.getLogger(__name__)


class MarketPriceRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_latest_prices(self) -> dict[int, dict]:
        """
        Возвращает последнюю цену для каждого инструмента.

        Используем DISTINCT ON — PostgreSQL-специфичная фича,
        которая эффективнее чем GROUP BY + subquery для этой задачи.

        DISTINCT ON (instrument_id) берёт первую строку для каждого
        уникального instrument_id после ORDER BY.
        """
        query = text("""
            SELECT DISTINCT ON (mp.instrument_id)
                mp.instrument_id,
                i.symbol,
                i.name,
                i.instrument_type,
                i.currency,
                mp.price,
                mp.price_change_pct,
                mp.recorded_at
            FROM market_prices mp
            JOIN instruments i ON i.id = mp.instrument_id
            ORDER BY mp.instrument_id, mp.recorded_at DESC
        """)

        result = await self.session.execute(query)
        rows = result.mappings().all()

        return {
            row["instrument_id"]: {
                "instrument_id": row["instrument_id"],
                "symbol": row["symbol"],
                "name": row["name"],
                "instrument_type": row["instrument_type"],
                "currency": row["currency"],
                "price": str(row["price"]),
                "price_change_pct": str(row["price_change_pct"]),
                "recorded_at": row["recorded_at"].isoformat(),
            }
            for row in rows
        }

    async def get_latest_price_for_instrument(
        self, instrument_id: int
    ) -> Decimal | None:
        """Последняя цена для конкретного инструмента."""
        query = (
            select(MarketPrice.price)
            .where(MarketPrice.instrument_id == instrument_id)
            .order_by(MarketPrice.recorded_at.desc())
            .limit(1)
        )
        result = await self.session.execute(query)
        return result.scalar_one_or_none()

    async def create_price(
        self,
        instrument_id: int,
        price: Decimal,
        price_change_pct: Decimal,
    ) -> MarketPrice:
        """Записать новую рыночную цену."""
        market_price = MarketPrice(
            instrument_id=instrument_id,
            price=price,
            price_change_pct=price_change_pct,
        )
        self.session.add(market_price)
        await self.session.flush()
        return market_price

    async def get_all_instruments(self) -> list[Instrument]:
        """Все инструменты — нужны симулятору цен."""
        result = await self.session.execute(select(Instrument))
        return list(result.scalars().all())