from datetime import datetime

from sqlalchemy import String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


# Тип инструмента — ограниченный набор значений
INSTRUMENT_TYPES = ("equity", "bond", "fx", "commodity", "derivative")


class Instrument(Base):
    __tablename__ = "instruments"

    id: Mapped[int] = mapped_column(primary_key=True)

    # Тикер: AAPL, EURUSD, BTC-USD
    symbol: Mapped[str] = mapped_column(String(20), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)

    instrument_type: Mapped[str] = mapped_column(String(20), nullable=False)

    # Валюта номинирования позиции
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="USD")

    created_at: Mapped[datetime] = mapped_column(
        server_default=func.now(), nullable=False
    )

    # Связи
    positions: Mapped[list["Position"]] = relationship(
        "Position", back_populates="instrument"
    )
    market_prices: Mapped[list["MarketPrice"]] = relationship(
        "MarketPrice", back_populates="instrument", lazy="selectin"
    )

    def __repr__(self) -> str:
        return f"<Instrument id={self.id} symbol={self.symbol!r}>"