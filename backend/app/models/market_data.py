import uuid
from datetime import date, datetime

from sqlalchemy import (
    JSON,
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Numeric,
    String,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin
from app.models.enums import IncidentSeverity, IncidentType, PriceField, QualityStatus

PRICE = Numeric(20, 8)


class PriceObservation(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "price_observations"
    __table_args__ = (
        UniqueConstraint(
            "instrument_id",
            "provider",
            "field",
            "observation_date",
            name="uq_price_obs_natural_key",
        ),
    )

    instrument_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("instruments.id"), nullable=False, index=True
    )
    provider: Mapped[str] = mapped_column(String(50), nullable=False)
    field: Mapped[PriceField] = mapped_column(nullable=False)
    value: Mapped[float] = mapped_column(PRICE, nullable=False)
    currency: Mapped[str] = mapped_column(String(3), ForeignKey("currencies.code"), nullable=False)
    observation_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    retrieved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    timezone: Mapped[str] = mapped_column(String(64), nullable=False, default="UTC")
    is_adjusted: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    source_frequency: Mapped[str] = mapped_column(String(20), nullable=False, default="daily")
    quality_status: Mapped[QualityStatus] = mapped_column(
        nullable=False, default=QualityStatus.VALID
    )

    instrument: Mapped["Instrument"] = relationship()  # noqa: F821


class FXObservation(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "fx_observations"
    __table_args__ = (
        UniqueConstraint(
            "base_currency",
            "quote_currency",
            "provider",
            "observation_date",
            name="uq_fx_obs_natural_key",
        ),
    )

    base_currency: Mapped[str] = mapped_column(
        String(3), ForeignKey("currencies.code"), nullable=False
    )
    quote_currency: Mapped[str] = mapped_column(
        String(3), ForeignKey("currencies.code"), nullable=False
    )
    provider: Mapped[str] = mapped_column(String(50), nullable=False)
    rate: Mapped[float] = mapped_column(PRICE, nullable=False)
    observation_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    retrieved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    quality_status: Mapped[QualityStatus] = mapped_column(
        nullable=False, default=QualityStatus.VALID
    )


class MacroSeriesDefinition(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Configurable macro-series catalogue entry (never hard-coded in business logic)."""

    __tablename__ = "macro_series_definitions"

    series_code: Mapped[str] = mapped_column(String(50), nullable=False, unique=True)
    display_name: Mapped[str] = mapped_column(String(255), nullable=False)
    provider: Mapped[str] = mapped_column(String(50), nullable=False, default="fred")
    units: Mapped[str] = mapped_column(String(100), nullable=False)
    frequency: Mapped[str] = mapped_column(String(20), nullable=False)
    category: Mapped[str] = mapped_column(String(100), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class MacroObservation(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "macro_observations"
    __table_args__ = (
        UniqueConstraint("series_code", "observation_date", name="uq_macro_obs_natural_key"),
    )

    series_code: Mapped[str] = mapped_column(
        String(50), ForeignKey("macro_series_definitions.series_code"), nullable=False, index=True
    )
    value: Mapped[float] = mapped_column(Numeric(24, 10), nullable=False)
    observation_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    release_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    retrieved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class DataQualityIncident(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "data_quality_incidents"

    instrument_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("instruments.id"), nullable=True, index=True
    )
    incident_type: Mapped[IncidentType] = mapped_column(nullable=False)
    severity: Mapped[IncidentSeverity] = mapped_column(nullable=False)
    details: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    detected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class ProviderStatus(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Circuit-breaker / health state per external data provider."""

    __tablename__ = "provider_status"

    provider: Mapped[str] = mapped_column(String(50), nullable=False, unique=True)
    circuit_state: Mapped[str] = mapped_column(String(20), nullable=False, default="closed")
    consecutive_failures: Mapped[int] = mapped_column(default=0, nullable=False)
    last_success_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_failure_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_error: Mapped[str | None] = mapped_column(String(1000), nullable=True)
