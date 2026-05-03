# Импортируем все модели здесь — это важно для Alembic
# Когда alembic/env.py импортирует Base, все модели уже должны быть
# зарегистрированы в Base.metadata, иначе миграция создаст пустую схему

from app.models.instrument import Instrument
from app.models.market_price import MarketPrice
from app.models.position import Position
from app.models.trading_desk import TradingDesk

__all__ = ["TradingDesk", "Instrument", "Position", "MarketPrice"]