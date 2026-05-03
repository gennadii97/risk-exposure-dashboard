"""
Seed script — наполняет БД тестовыми данными.
Запуск: docker compose exec app uv run python -m app.scripts.seed_data
"""

import asyncio
import logging
import random
from decimal import Decimal

from sqlalchemy import text

from app.database import AsyncSessionFactory
from app.models.instrument import Instrument
from app.models.market_price import MarketPrice
from app.models.position import Position
from app.models.trading_desk import TradingDesk

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Данные
# ---------------------------------------------------------------------------

TRADING_DESKS = [
    {
        "name": "Equities EU",
        "description": "European equity trading desk — blue chips and mid-caps",
        "risk_limit": Decimal("50000000"),  # 50M USD
    },
    {
        "name": "Fixed Income",
        "description": "Government and corporate bond trading",
        "risk_limit": Decimal("100000000"),  # 100M USD
    },
    {
        "name": "FX & Commodities",
        "description": "Foreign exchange and commodity derivatives",
        "risk_limit": Decimal("75000000"),  # 75M USD
    },
    {
        "name": "Emerging Markets",
        "description": "EM equities and local currency bonds",
        "risk_limit": Decimal("30000000"),  # 30M USD
    },
]

INSTRUMENTS = [
    # Equities EU
    {"symbol": "ASML.AS", "name": "ASML Holding", "instrument_type": "equity", "currency": "EUR", "base_price": Decimal("850.00")},
    {"symbol": "SAP.DE",  "name": "SAP SE",        "instrument_type": "equity", "currency": "EUR", "base_price": Decimal("195.00")},
    {"symbol": "LVMH.PA", "name": "LVMH",           "instrument_type": "equity", "currency": "EUR", "base_price": Decimal("720.00")},
    {"symbol": "SIE.DE",  "name": "Siemens AG",     "instrument_type": "equity", "currency": "EUR", "base_price": Decimal("185.00")},
    {"symbol": "NESN.SW", "name": "Nestlé SA",      "instrument_type": "equity", "currency": "CHF", "base_price": Decimal("95.00")},

    # Fixed Income
    {"symbol": "DE10Y",   "name": "German Bund 10Y",    "instrument_type": "bond", "currency": "EUR", "base_price": Decimal("98.50")},
    {"symbol": "FR10Y",   "name": "French OAT 10Y",     "instrument_type": "bond", "currency": "EUR", "base_price": Decimal("97.20")},
    {"symbol": "IT10Y",   "name": "Italian BTP 10Y",    "instrument_type": "bond", "currency": "EUR", "base_price": Decimal("94.80")},
    {"symbol": "US10Y",   "name": "US Treasury 10Y",    "instrument_type": "bond", "currency": "USD", "base_price": Decimal("96.40")},
    {"symbol": "UK10Y",   "name": "UK Gilt 10Y",        "instrument_type": "bond", "currency": "GBP", "base_price": Decimal("95.10")},

    # FX & Commodities
    {"symbol": "EURUSD",  "name": "Euro / US Dollar",   "instrument_type": "fx",        "currency": "USD", "base_price": Decimal("1.0850")},
    {"symbol": "GBPUSD",  "name": "GBP / US Dollar",    "instrument_type": "fx",        "currency": "USD", "base_price": Decimal("1.2650")},
    {"symbol": "USDJPY",  "name": "US Dollar / Yen",    "instrument_type": "fx",        "currency": "JPY", "base_price": Decimal("149.50")},
    {"symbol": "XAU",     "name": "Gold Spot",          "instrument_type": "commodity", "currency": "USD", "base_price": Decimal("2050.00")},
    {"symbol": "XBR",     "name": "Brent Crude Oil",    "instrument_type": "commodity", "currency": "USD", "base_price": Decimal("82.50")},

    # Emerging Markets
    {"symbol": "EEM",     "name": "iShares MSCI EM ETF",     "instrument_type": "equity", "currency": "USD", "base_price": Decimal("42.50")},
    {"symbol": "VWO",     "name": "Vanguard FTSE EM ETF",    "instrument_type": "equity", "currency": "USD", "base_price": Decimal("45.80")},
    {"symbol": "INFY.NS", "name": "Infosys Ltd",             "instrument_type": "equity", "currency": "INR", "base_price": Decimal("1850.00")},
    {"symbol": "VALE3",   "name": "Vale SA",                 "instrument_type": "equity", "currency": "BRL", "base_price": Decimal("68.40")},
    {"symbol": "BABA",    "name": "Alibaba Group",           "instrument_type": "equity", "currency": "USD", "base_price": Decimal("78.20")},
]

# Какие инструменты торгует каждый desk (по индексу в списке INSTRUMENTS)
DESK_INSTRUMENTS = {
    "Equities EU":      [0, 1, 2, 3, 4],        # ASML, SAP, LVMH, Siemens, Nestlé
    "Fixed Income":     [5, 6, 7, 8, 9],         # Bund, OAT, BTP, Treasury, Gilt
    "FX & Commodities": [10, 11, 12, 13, 14],    # EURUSD, GBPUSD, USDJPY, Gold, Brent
    "Emerging Markets": [15, 16, 17, 18, 19],    # EEM, VWO, Infosys, Vale, Alibaba
}


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def random_quantity(instrument_type: str) -> Decimal:
    """
    Генерирует реалистичное количество в зависимости от типа инструмента.
    FX торгуется миллионами, акции — тысячами.
    Отрицательное количество = short позиция.
    """
    ranges = {
        "equity":    (1_000,   50_000),
        "bond":      (100,     10_000),    # номинал в тысячах
        "fx":        (100_000, 5_000_000),
        "commodity": (100,     5_000),
        "derivative":(10,      1_000),
    }
    lo, hi = ranges.get(instrument_type, (100, 10_000))
    qty = random.randint(lo, hi)

    # ~20% позиций — short (отрицательные)
    if random.random() < 0.2:
        qty = -qty

    return Decimal(qty)


def simulate_price_history(base_price: Decimal, steps: int = 10) -> list[Decimal]:
    """
    Генерирует историю цен — случайное блуждание вокруг base_price.
    Каждый шаг ±0.5% от предыдущей цены.
    """
    prices = [base_price]
    for _ in range(steps - 1):
        change_pct = Decimal(str(random.uniform(-0.005, 0.005)))
        new_price = prices[-1] * (1 + change_pct)
        # Цена не может стать отрицательной
        prices.append(max(new_price, Decimal("0.0001")))
    return prices


# ---------------------------------------------------------------------------
# Main seed function
# ---------------------------------------------------------------------------

async def seed() -> None:
    async with AsyncSessionFactory() as session:
        # Проверяем — если данные уже есть, не дублируем
        result = await session.execute(text("SELECT COUNT(*) FROM trading_desks"))
        count = result.scalar()
        if count > 0:
            logger.info("Database already seeded (%d desks found). Skipping.", count)
            return

        logger.info("Seeding database...")

        # 1. Создаём trading desks
        desks: dict[str, TradingDesk] = {}
        for desk_data in TRADING_DESKS:
            desk = TradingDesk(**desk_data)
            session.add(desk)
            desks[desk_data["name"]] = desk

        await session.flush()  # flush даёт нам desk.id без commit
        logger.info("Created %d trading desks", len(desks))

        # 2. Создаём инструменты
        instruments: list[Instrument] = []
        for instr_data in INSTRUMENTS:
            base_price = instr_data.pop("base_price")  # убираем из kwargs
            instrument = Instrument(**instr_data)
            session.add(instrument)
            instruments.append(instrument)
            instrument._base_price = base_price  # временно сохраняем для шага 4

        await session.flush()
        logger.info("Created %d instruments", len(instruments))

        # 3. Создаём позиции — каждый desk торгует своими инструментами
        position_count = 0
        for desk_name, instrument_indices in DESK_INSTRUMENTS.items():
            desk = desks[desk_name]
            for idx in instrument_indices:
                instrument = instruments[idx]
                position = Position(
                    desk_id=desk.id,
                    instrument_id=instrument.id,
                    quantity=random_quantity(instrument.instrument_type),
                    entry_price=instrument._base_price,
                )
                session.add(position)
                position_count += 1

        await session.flush()
        logger.info("Created %d positions", position_count)

        # 4. Создаём историю рыночных цен для каждого инструмента
        price_count = 0
        for instrument in instruments:
            price_history = simulate_price_history(instrument._base_price, steps=10)
            prev_price = price_history[0]

            for price in price_history:
                # Считаем изменение в % относительно предыдущей цены
                if prev_price != 0:
                    change_pct = ((price - prev_price) / prev_price) * 100
                else:
                    change_pct = Decimal("0")

                market_price = MarketPrice(
                    instrument_id=instrument.id,
                    price=price.quantize(Decimal("0.000001")),
                    price_change_pct=change_pct.quantize(Decimal("0.0001")),
                )
                session.add(market_price)
                price_count += 1
                prev_price = price

        await session.commit()
        logger.info("Created %d market price records", price_count)
        logger.info("✅ Seed complete!")


if __name__ == "__main__":
    asyncio.run(seed())