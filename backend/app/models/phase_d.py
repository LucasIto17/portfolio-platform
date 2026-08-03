"""Models for Phase D functionality (optimisation, scenarios, rebalancing,
transactions, reporting, alerts). Tables are created by migrations so the
schema is stable, but the associated business logic is scaffolded rather than
fully implemented in this vertical slice — see docs/production-readiness.md.
"""

import uuid
from datetime import date, datetime

from sqlalchemy import JSON, Date, DateTime, ForeignKey, Numeric, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class Account(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Sub-portfolio "sleeve" grouping of positions. Scaffolded."""

    __tablename__ = "accounts"

    portfolio_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("portfolios.id"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)


class Transaction(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "transactions"

    portfolio_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("portfolios.id"), nullable=False, index=True
    )
    instrument_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("instruments.id"), nullable=True
    )
    transaction_type: Mapped[str] = mapped_column(
        String(20), nullable=False
    )  # buy/sell/dividend/deposit/withdrawal
    quantity: Mapped[float | None] = mapped_column(Numeric(20, 6), nullable=True)
    price: Mapped[float | None] = mapped_column(Numeric(20, 6), nullable=True)
    amount: Mapped[float] = mapped_column(Numeric(20, 6), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), ForeignKey("currencies.code"), nullable=False)
    trade_date: Mapped[date] = mapped_column(Date, nullable=False)
    settlement_date: Mapped[date | None] = mapped_column(Date, nullable=True)


class CorporateAction(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "corporate_actions"

    instrument_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("instruments.id"), nullable=False, index=True
    )
    action_type: Mapped[str] = mapped_column(
        String(20), nullable=False
    )  # split/dividend/spinoff/merger
    ex_date: Mapped[date] = mapped_column(Date, nullable=False)
    details: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)


class OptimisationRun(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "optimisation_runs"

    portfolio_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("portfolios.id"), nullable=False, index=True
    )
    calculation_run_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("calculation_runs.id"), nullable=True
    )
    objective: Mapped[str] = mapped_column(String(50), nullable=False)
    constraints: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    solver_status: Mapped[str] = mapped_column(String(30), nullable=False)
    result_weights: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    diagnostics: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)


class ScenarioDefinition(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "scenario_definitions"

    name: Mapped[str] = mapped_column(String(255), nullable=False)
    scenario_type: Mapped[str] = mapped_column(
        String(30), nullable=False
    )  # historical/hypothetical
    definition: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)


class ScenarioResult(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "scenario_results"

    portfolio_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("portfolios.id"), nullable=False, index=True
    )
    scenario_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("scenario_definitions.id"), nullable=False
    )
    estimated_impact: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    assumptions: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)


class RebalancingProposal(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "rebalancing_proposals"

    portfolio_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("portfolios.id"), nullable=False, index=True
    )
    target_weights: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    tolerance_bands: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    turnover: Mapped[float | None] = mapped_column(Numeric(10, 6), nullable=True)
    residual_cash: Mapped[float | None] = mapped_column(Numeric(20, 6), nullable=True)


class ProposedTrade(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "proposed_trades"

    proposal_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("rebalancing_proposals.id"), nullable=False, index=True
    )
    instrument_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("instruments.id"), nullable=False
    )
    side: Mapped[str] = mapped_column(String(4), nullable=False)  # buy/sell
    quantity: Mapped[float] = mapped_column(Numeric(20, 6), nullable=False)
    estimated_price: Mapped[float] = mapped_column(Numeric(20, 6), nullable=False)


class Report(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "reports"

    portfolio_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("portfolios.id"), nullable=False, index=True
    )
    report_type: Mapped[str] = mapped_column(String(30), nullable=False)
    format: Mapped[str] = mapped_column(String(10), nullable=False)
    generated_by: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id"), nullable=False
    )
    storage_path: Mapped[str | None] = mapped_column(String(500), nullable=True)
    data_as_of: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class Alert(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "alerts"

    portfolio_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("portfolios.id"), nullable=False, index=True
    )
    alert_type: Mapped[str] = mapped_column(String(50), nullable=False)
    severity: Mapped[str] = mapped_column(String(20), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
