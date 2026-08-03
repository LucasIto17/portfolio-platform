import uuid
from datetime import date, datetime
from decimal import Decimal

from pydantic import Field, model_validator

from app.schemas.common import ApiModel


class PositionCreate(ApiModel):
    """Positions may be specified via quantity, market value, or target weight
    (service layer resolves the others using the latest valid price) — see
    docs/specification.md section 2."""

    symbol: str = Field(min_length=1, max_length=32)
    quantity: Decimal | None = Field(default=None)
    market_value: Decimal | None = Field(default=None)
    target_weight: Decimal | None = Field(default=None, ge=0, le=1)
    purchase_price: Decimal | None = Field(default=None, ge=0)
    currency: str = Field(min_length=3, max_length=3)
    opened_at: date | None = None

    @model_validator(mode="after")
    def _at_least_one_sizing_field(self) -> "PositionCreate":
        # Negative-quantity (short) validation is NOT done here: whether a
        # short position is permitted depends on the target portfolio's
        # `allow_short_positions` flag, which this schema has no visibility
        # into. That check lives in `position_service.add_position`.
        if self.quantity is None and self.market_value is None and self.target_weight is None:
            raise ValueError("One of quantity, market_value, or target_weight is required")
        return self


class PositionUpdate(ApiModel):
    quantity: Decimal | None = None
    purchase_price: Decimal | None = Field(default=None, ge=0)
    target_weight: Decimal | None = Field(default=None, ge=0, le=1)


class PositionRead(ApiModel):
    id: uuid.UUID
    portfolio_id: uuid.UUID
    instrument_id: uuid.UUID
    symbol: str
    quantity: Decimal
    purchase_price: Decimal | None
    target_weight: Decimal | None
    currency: str
    opened_at: datetime | None


class CsvImportRowError(ApiModel):
    row_number: int
    message: str


class CsvImportResult(ApiModel):
    imported_count: int
    skipped_count: int
    errors: list[CsvImportRowError]
