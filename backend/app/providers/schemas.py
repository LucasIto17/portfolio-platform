"""Canonical, provider-neutral data-transfer objects. Every adapter (Yahoo,
FRED, or a future licensed vendor) must map its native response into these
shapes — no downstream code should ever see a vendor-specific field name.
"""

from __future__ import annotations

from datetime import date, datetime

from pydantic import BaseModel, ConfigDict


class PriceObservationDTO(BaseModel):
    model_config = ConfigDict(frozen=True)

    symbol: str
    provider: str
    field: str  # open|high|low|close|adj_close|volume|dividend|split_ratio
    value: float
    currency: str
    observation_date: date
    retrieved_at: datetime
    timezone: str
    is_adjusted: bool
    source_frequency: str = "daily"


class InstrumentMetadataDTO(BaseModel):
    model_config = ConfigDict(frozen=True)

    symbol: str
    name: str
    asset_class: str
    currency: str
    exchange_mic: str | None = None
    exchange_timezone: str | None = None
    country: str | None = None
    sector: str | None = None


class FxObservationDTO(BaseModel):
    model_config = ConfigDict(frozen=True)

    base_currency: str
    quote_currency: str
    provider: str
    rate: float
    observation_date: date
    retrieved_at: datetime


class MacroSeriesMetadataDTO(BaseModel):
    model_config = ConfigDict(frozen=True)

    series_code: str
    display_name: str
    provider: str
    units: str
    frequency: str
    category: str


class MacroObservationDTO(BaseModel):
    model_config = ConfigDict(frozen=True)

    series_code: str
    value: float
    observation_date: date
    release_date: date | None
    retrieved_at: datetime
