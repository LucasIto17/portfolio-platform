"""Import every model module so Alembic autogenerate sees the full metadata."""

from app.models.audit import AuditEvent
from app.models.calculation import CalculationRun, PortfolioSnapshot
from app.models.instrument import Benchmark, Currency, Exchange, Instrument, InstrumentIdentifier
from app.models.market_data import (
    DataQualityIncident,
    FXObservation,
    MacroObservation,
    MacroSeriesDefinition,
    PriceObservation,
    ProviderStatus,
)
from app.models.organization import Organization
from app.models.phase_d import (
    Account,
    Alert,
    CorporateAction,
    OptimisationRun,
    ProposedTrade,
    RebalancingProposal,
    Report,
    ScenarioDefinition,
    ScenarioResult,
    Transaction,
)
from app.models.portfolio import CashBalance, Portfolio, PortfolioVersion, Position
from app.models.user import Role, User

__all__ = [
    "Organization",
    "User",
    "Role",
    "Currency",
    "Exchange",
    "Instrument",
    "InstrumentIdentifier",
    "Benchmark",
    "Portfolio",
    "PortfolioVersion",
    "Position",
    "CashBalance",
    "PriceObservation",
    "FXObservation",
    "MacroSeriesDefinition",
    "MacroObservation",
    "DataQualityIncident",
    "ProviderStatus",
    "CalculationRun",
    "PortfolioSnapshot",
    "AuditEvent",
    "Account",
    "Transaction",
    "CorporateAction",
    "OptimisationRun",
    "ScenarioDefinition",
    "ScenarioResult",
    "RebalancingProposal",
    "ProposedTrade",
    "Report",
    "Alert",
]
