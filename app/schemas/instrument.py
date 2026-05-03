from datetime import datetime
from decimal import Decimal
from pydantic import BaseModel


class InstrumentResponse(BaseModel):
    id: int
    symbol: str
    name: str
    instrument_type: str
    currency: str
    created_at: datetime

    model_config = {"from_attributes": True}


class MarketPriceResponse(BaseModel):
    instrument_id: int
    symbol: str
    name: str
    instrument_type: str
    currency: str
    price: Decimal
    price_change_pct: Decimal
    recorded_at: str

    model_config = {"from_attributes": True}