import uuid
from datetime import datetime

from sqlalchemy import JSON, DateTime, ForeignKey, Numeric, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin
from app.models.enums import PortfolioStatus

MONEY = Numeric(20, 6)
QUANTITY = Numeric(20, 6)
WEIGHT = Numeric(10, 8)


class Portfolio(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "portfolios"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("organizations.id"), nullable=False, index=True
    )
    owner_user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    base_currency: Mapped[str] = mapped_column(
        String(3), ForeignKey("currencies.code"), nullable=False
    )
    status: Mapped[PortfolioStatus] = mapped_column(default=PortfolioStatus.ACTIVE, nullable=False)
    benchmark_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("benchmarks.id"), nullable=True
    )
    allow_short_positions: Mapped[bool] = mapped_column(default=False, nullable=False)
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    positions: Mapped[list["Position"]] = relationship(
        back_populates="portfolio", cascade="all, delete-orphan"
    )
    cash_balances: Mapped[list["CashBalance"]] = relationship(
        back_populates="portfolio", cascade="all, delete-orphan"
    )
    versions: Mapped[list["PortfolioVersion"]] = relationship(
        back_populates="portfolio",
        cascade="all, delete-orphan",
        order_by="PortfolioVersion.version_number",
    )
    benchmark: Mapped["Benchmark | None"] = relationship()  # noqa: F821
    organization: Mapped["Organization"] = relationship(back_populates="portfolios")  # noqa: F821


class PortfolioVersion(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "portfolio_versions"

    portfolio_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("portfolios.id"), nullable=False, index=True
    )
    version_number: Mapped[int] = mapped_column(nullable=False)
    snapshot_of_positions: Mapped[dict] = mapped_column(JSON, nullable=False)
    change_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_by: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id"), nullable=False
    )

    portfolio: Mapped["Portfolio"] = relationship(back_populates="versions")


class Position(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "positions"

    portfolio_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("portfolios.id"), nullable=False, index=True
    )
    instrument_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("instruments.id"), nullable=False, index=True
    )
    quantity: Mapped[float] = mapped_column(QUANTITY, nullable=False)
    purchase_price: Mapped[float | None] = mapped_column(MONEY, nullable=True)
    target_weight: Mapped[float | None] = mapped_column(WEIGHT, nullable=True)
    currency: Mapped[str] = mapped_column(String(3), ForeignKey("currencies.code"), nullable=False)
    opened_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    portfolio: Mapped["Portfolio"] = relationship(back_populates="positions")
    instrument: Mapped["Instrument"] = relationship()  # noqa: F821


class CashBalance(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "cash_balances"

    portfolio_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("portfolios.id"), nullable=False, index=True
    )
    currency: Mapped[str] = mapped_column(String(3), ForeignKey("currencies.code"), nullable=False)
    amount: Mapped[float] = mapped_column(MONEY, nullable=False, default=0)

    portfolio: Mapped["Portfolio"] = relationship(back_populates="cash_balances")
