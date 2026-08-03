import uuid
from datetime import datetime

from pydantic import Field

from app.schemas.common import ApiModel


class PortfolioCreate(ApiModel):
    name: str = Field(min_length=1, max_length=255)
    description: str | None = None
    base_currency: str = Field(min_length=3, max_length=3)
    benchmark_id: uuid.UUID | None = None
    allow_short_positions: bool = False


class PortfolioUpdate(ApiModel):
    name: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = None
    benchmark_id: uuid.UUID | None = None
    allow_short_positions: bool | None = None


class PortfolioRead(ApiModel):
    id: uuid.UUID
    organization_id: uuid.UUID
    owner_user_id: uuid.UUID
    name: str
    description: str | None
    base_currency: str
    status: str
    benchmark_id: uuid.UUID | None
    allow_short_positions: bool
    created_at: datetime
    updated_at: datetime


class PortfolioListItem(ApiModel):
    id: uuid.UUID
    name: str
    base_currency: str
    status: str
    position_count: int
    updated_at: datetime


class PortfolioVersionRead(ApiModel):
    id: uuid.UUID
    version_number: int
    change_reason: str | None
    created_at: datetime
