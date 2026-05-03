from decimal import Decimal
from pydantic import BaseModel, field_validator


class DeskExposureSummary(BaseModel):
    """Агрегированный exposure одного desk — для списка всех desks."""
    desk_id: int
    desk_name: str
    risk_limit: Decimal
    position_count: int
    total_exposure: Decimal
    long_exposure: Decimal
    short_exposure: Decimal
    net_exposure: Decimal
    risk_utilization_pct: Decimal
    unrealized_pnl: Decimal

    # Вычисляемое поле — превышен ли risk limit
    @property
    def is_limit_breached(self) -> bool:
        return self.total_exposure > self.risk_limit

    model_config = {"from_attributes": True}


class PositionDetail(BaseModel):
    """Детали одной позиции внутри desk."""
    position_id: int
    symbol: str
    instrument_name: str
    instrument_type: str
    currency: str
    quantity: Decimal
    entry_price: Decimal
    current_price: Decimal
    market_value: Decimal
    abs_exposure: Decimal
    unrealized_pnl: Decimal
    price_change_pct: Decimal

    model_config = {"from_attributes": True}


class DeskExposureDetail(BaseModel):
    """Детальный exposure одного desk с позициями."""
    desk_id: int
    desk_name: str
    description: str | None
    risk_limit: Decimal
    positions: list[PositionDetail]

    model_config = {"from_attributes": True}


class AllDesksExposureResponse(BaseModel):
    """Ответ endpoint GET /exposure/desks."""
    desks: list[DeskExposureSummary]
    total_desks: int
    breached_desks: int          # сколько desks превысили лимит
    cached: bool                 # пришло из кэша или из БД


class CacheInvalidationResponse(BaseModel):
    """Ответ после инвалидации кэша."""
    keys_deleted: int
    message: str