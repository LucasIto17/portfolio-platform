import uuid

from app.schemas.common import ApiModel


class InstrumentRead(ApiModel):
    id: uuid.UUID
    symbol: str
    name: str
    asset_class: str
    currency: str
    sector: str | None = None
    country: str | None = None
    is_active: bool


class InstrumentSearchResult(ApiModel):
    results: list[InstrumentRead]
    query: str


class BenchmarkRead(ApiModel):
    id: uuid.UUID
    symbol: str
    name: str
    currency: str
