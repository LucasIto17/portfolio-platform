import uuid

from sqlalchemy import JSON, ForeignKey, String, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin
from app.models.enums import AssetClass


class Exchange(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "exchanges"

    mic: Mapped[str] = mapped_column(String(10), nullable=False, unique=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    timezone: Mapped[str] = mapped_column(String(64), nullable=False, default="UTC")


class Currency(Base):
    __tablename__ = "currencies"

    code: Mapped[str] = mapped_column(String(3), primary_key=True)  # ISO 4217
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    minor_unit_digits: Mapped[int] = mapped_column(default=2, nullable=False)


class Instrument(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "instruments"
    __table_args__ = (
        UniqueConstraint("symbol", "exchange_id", name="uq_instrument_symbol_exchange"),
    )

    symbol: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    asset_class: Mapped[AssetClass] = mapped_column(nullable=False)
    currency: Mapped[str] = mapped_column(String(3), ForeignKey("currencies.code"), nullable=False)
    exchange_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("exchanges.id"), nullable=True
    )
    # Sector/geography intentionally nullable: without a licensed classification
    # feed the app must not invent these values (see docs/methodology.md).
    sector: Mapped[str | None] = mapped_column(String(100), nullable=True)
    country: Mapped[str | None] = mapped_column(String(2), nullable=True)
    instrument_metadata: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    is_active: Mapped[bool] = mapped_column(default=True, nullable=False)

    identifiers: Mapped[list["InstrumentIdentifier"]] = relationship(back_populates="instrument")
    exchange: Mapped["Exchange | None"] = relationship()


class InstrumentIdentifier(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "instrument_identifiers"
    __table_args__ = (UniqueConstraint("id_type", "value", name="uq_identifier_type_value"),)

    instrument_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("instruments.id"), nullable=False, index=True
    )
    id_type: Mapped[str] = mapped_column(String(20), nullable=False)  # ISIN, CUSIP, FIGI, ticker
    value: Mapped[str] = mapped_column(String(64), nullable=False)

    instrument: Mapped["Instrument"] = relationship(back_populates="identifiers")


class Benchmark(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "benchmarks"

    symbol: Mapped[str] = mapped_column(String(32), nullable=False, unique=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), ForeignKey("currencies.code"), nullable=False)
