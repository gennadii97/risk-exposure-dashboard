from datetime import datetime
from decimal import Decimal

from sqlalchemy import Numeric, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class TradingDesk(Base):
    __tablename__ = "trading_desks"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Максимально допустимый риск для этого desk (в USD)
    # Numeric(18, 2) — финансовые данные всегда через Decimal, не float
    # float имеет ошибки округления: 0.1 + 0.2 = 0.30000000000000004
    risk_limit: Mapped[Decimal] = mapped_column(
        Numeric(18, 2), nullable=False, default=0
    )

    created_at: Mapped[datetime] = mapped_column(
        server_default=func.now(),  # PostgreSQL ставит время, не Python
        nullable=False,
    )

    # Relationship — SQLAlchemy подтянет позиции при необходимости
    # back_populates — двусторонняя связь с Position.desk
    positions: Mapped[list["Position"]] = relationship(
        "Position", back_populates="desk", lazy="selectin"
    )

    def __repr__(self) -> str:
        return f"<TradingDesk id={self.id} name={self.name!r}>"