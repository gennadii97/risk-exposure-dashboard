"""
Repository для позиций и агрегации risk exposure.

Ключевой запрос: для каждого desk посчитать суммарный exposure
(quantity × latest_market_price) по всем позициям.

Это тяжёлый запрос — именно его мы кэшируем в Redis.
"""

import logging
from decimal import Decimal

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger(__name__)


class PositionRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_exposure_by_desk(self) -> list[dict]:
        """
        Агрегированный risk exposure по всем trading desks.

        Разбор запроса:
        1. LATERAL subquery — для каждой позиции берём последнюю цену.
           LATERAL позволяет subquery ссылаться на строки внешнего запроса.
           Это эффективнее чем JOIN + GROUP BY для получения последней записи.

        2. quantity * latest_price = market_value (текущая стоимость позиции)

        3. ABS(market_value) — exposure считается по абсолютной стоимости,
           short позиции тоже создают риск.

        4. FILTER (WHERE quantity > 0) — отдельно считаем long и short exposure.

        5. risk_utilization — % использования risk limit.
        """
        query = text("""
            WITH position_values AS (
                SELECT
                    p.id                            AS position_id,
                    p.desk_id,
                    p.instrument_id,
                    p.quantity,
                    p.entry_price,
                    latest.price                    AS current_price,
                    p.quantity * latest.price       AS market_value,
                    ABS(p.quantity * latest.price)  AS abs_exposure,
                    i.symbol,
                    i.instrument_type,
                    i.currency
                FROM positions p
                JOIN instruments i ON i.id = p.instrument_id
                -- LATERAL: для каждой строки positions выполняем subquery
                -- и берём только последнюю цену этого инструмента
                JOIN LATERAL (
                    SELECT price
                    FROM market_prices mp
                    WHERE mp.instrument_id = p.instrument_id
                    ORDER BY mp.recorded_at DESC
                    LIMIT 1
                ) latest ON true
            )
            SELECT
                d.id                                AS desk_id,
                d.name                              AS desk_name,
                d.risk_limit,
                COUNT(pv.position_id)               AS position_count,

                -- Суммарный exposure (абсолютная стоимость всех позиций)
                SUM(pv.abs_exposure)                AS total_exposure,

                -- Long exposure (только положительные позиции)
                COALESCE(SUM(pv.market_value)
                    FILTER (WHERE pv.quantity > 0), 0) AS long_exposure,

                -- Short exposure (только отрицательные позиции, берём ABS)
                COALESCE(ABS(SUM(pv.market_value)
                    FILTER (WHERE pv.quantity < 0)), 0) AS short_exposure,

                -- Net exposure = long - |short|
                SUM(pv.market_value)                AS net_exposure,

                -- % использования risk limit
                ROUND(
                    SUM(pv.abs_exposure) / d.risk_limit * 100,
                    2
                )                                   AS risk_utilization_pct,

                -- Unrealized P&L = (current_price - entry_price) * quantity
                SUM((pv.current_price - pv.entry_price) * pv.quantity) AS unrealized_pnl

            FROM trading_desks d
            LEFT JOIN position_values pv ON pv.desk_id = d.id
            GROUP BY d.id, d.name, d.risk_limit
            ORDER BY total_exposure DESC NULLS LAST
        """)

        result = await self.session.execute(query)
        rows = result.mappings().all()

        return [
            {
                "desk_id": row["desk_id"],
                "desk_name": row["desk_name"],
                "risk_limit": str(row["risk_limit"]),
                "position_count": row["position_count"],
                "total_exposure": str(row["total_exposure"] or 0),
                "long_exposure": str(row["long_exposure"] or 0),
                "short_exposure": str(row["short_exposure"] or 0),
                "net_exposure": str(row["net_exposure"] or 0),
                "risk_utilization_pct": str(row["risk_utilization_pct"] or 0),
                "unrealized_pnl": str(row["unrealized_pnl"] or 0),
            }
            for row in rows
        ]

    async def get_exposure_by_desk_id(self, desk_id: int) -> dict | None:
        """
        Детальный exposure для одного desk с разбивкой по инструментам.
        Тот же паттерн LATERAL, но добавляем детали по каждой позиции.
        """
        query = text("""
            SELECT
                d.id                                AS desk_id,
                d.name                              AS desk_name,
                d.description,
                d.risk_limit,
                p.id                                AS position_id,
                i.symbol,
                i.name                              AS instrument_name,
                i.instrument_type,
                i.currency,
                p.quantity,
                p.entry_price,
                latest.price                        AS current_price,
                p.quantity * latest.price           AS market_value,
                ABS(p.quantity * latest.price)      AS abs_exposure,
                (latest.price - p.entry_price)
                    * p.quantity                    AS unrealized_pnl,
                latest.price_change_pct
            FROM trading_desks d
            JOIN positions p ON p.desk_id = d.id
            JOIN instruments i ON i.id = p.instrument_id
            JOIN LATERAL (
                SELECT price, price_change_pct
                FROM market_prices mp
                WHERE mp.instrument_id = p.instrument_id
                ORDER BY mp.recorded_at DESC
                LIMIT 1
            ) latest ON true
            WHERE d.id = :desk_id
            ORDER BY abs_exposure DESC
        """)

        result = await self.session.execute(query, {"desk_id": desk_id})
        rows = result.mappings().all()

        if not rows:
            return None

        first = rows[0]
        positions = [
            {
                "position_id": row["position_id"],
                "symbol": row["symbol"],
                "instrument_name": row["instrument_name"],
                "instrument_type": row["instrument_type"],
                "currency": row["currency"],
                "quantity": str(row["quantity"]),
                "entry_price": str(row["entry_price"]),
                "current_price": str(row["current_price"]),
                "market_value": str(row["market_value"]),
                "abs_exposure": str(row["abs_exposure"]),
                "unrealized_pnl": str(row["unrealized_pnl"]),
                "price_change_pct": str(row["price_change_pct"]),
            }
            for row in rows
        ]

        return {
            "desk_id": first["desk_id"],
            "desk_name": first["desk_name"],
            "description": first["description"],
            "risk_limit": str(first["risk_limit"]),
            "positions": positions,
        }