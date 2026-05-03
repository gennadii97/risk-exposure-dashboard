from datetime import datetime
from decimal import Decimal

from sqlalchemy import ForeignKey, Index, Numeric, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class MarketPrice(Base):
    __tablename__ = "market_prices"

    id: Mapped[int] = mapped_column(primary_key=True)

    instrument_id: Mapped[int] = mapped_column(
        ForeignKey("instruments.id", ondelete="CASCADE"), nullable=False
    )

    price: Mapped[Decimal] = mapped_column(Numeric(18, 6), nullable=False)

    # Изменение цены в % относительно предыдущей записи
    price_change_pct: Mapped[Decimal] = mapped_column(
        Numeric(8, 4), nullable=False, default=0
    )

    recorded_at: Mapped[datetime] = mapped_column(
        server_default=func.now(), nullable=False
    )

    instrument: Mapped["Instrument"] = relationship(
        "Instrument", back_populates="market_prices"
    )

    # Составной индекс — ускоряет запрос "последняя цена для инструмента X"
    # Именно такой запрос делаем при каждом расчёте exposure
    __table_args__ = (
        Index("ix_market_prices_instrument_recorded", "instrument_id", "recorded_at"),
    )

    def __repr__(self) -> str:
        return f"<MarketPrice instrument_id={self.instrument_id} price={self.price}>"