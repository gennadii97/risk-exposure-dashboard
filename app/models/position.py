from datetime import datetime
from decimal import Decimal

from sqlalchemy import ForeignKey, Numeric, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class Position(Base):
    __tablename__ = "positions"

    id: Mapped[int] = mapped_column(primary_key=True)

    # ForeignKey — ссылка на trading desk
    desk_id: Mapped[int] = mapped_column(
        ForeignKey("trading_desks.id", ondelete="CASCADE"), nullable=False, index=True
    )

    instrument_id: Mapped[int] = mapped_column(
        ForeignKey("instruments.id", ondelete="CASCADE"), nullable=False, index=True
    )

    # Количество единиц инструмента (может быть отрицательным — short позиция)
    quantity: Mapped[Decimal] = mapped_column(Numeric(18, 6), nullable=False)

    # Цена входа в позицию
    entry_price: Mapped[Decimal] = mapped_column(Numeric(18, 6), nullable=False)

    updated_at: Mapped[datetime] = mapped_column(
        server_default=func.now(),
        onupdate=func.now(),  # автоматически обновляется при изменении
        nullable=False,
    )

    # Relationships
    desk: Mapped["TradingDesk"] = relationship("TradingDesk", back_populates="positions")
    instrument: Mapped["Instrument"] = relationship(
        "Instrument", back_populates="positions"
    )

    @property
    def market_value(self) -> Decimal | None:
        """
        Текущая рыночная стоимость позиции.
        Доступна только если instrument и его цены загружены.
        """
        if not self.instrument or not self.instrument.market_prices:
            return None
        latest_price = self.instrument.market_prices[-1].price
        return self.quantity * latest_price

    def __repr__(self) -> str:
        return f"<Position id={self.id} desk_id={self.desk_id} instrument_id={self.instrument_id}>"