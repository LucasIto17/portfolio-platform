import uuid
from datetime import date, datetime
from decimal import Decimal

from pydantic import Field

from app.schemas.common import ApiModel


class AnalyticsRunRequest(ApiModel):
    """All assumptions are explicit and echoed back in the response so every
    number is reproducible — see docs/methodology.md."""

    start_date: date | None = None
    end_date: date | None = None
    frequency: str = Field(default="daily", pattern="^(daily|weekly|monthly)$")
    benchmark_id: uuid.UUID | None = None
    risk_free_series: str = Field(default="DGS3MO")
    var_confidence: float = Field(default=0.95, gt=0.5, lt=1.0)
    monte_carlo_paths: int = Field(default=10_000, ge=1000, le=100_000)
    monte_carlo_seed: int = Field(default=42)
    covariance_estimator: str = Field(default="sample", pattern="^(sample|ewma|shrinkage)$")
    min_acceptable_return: float = Field(default=0.0)


class PositionValuation(ApiModel):
    instrument_id: uuid.UUID
    symbol: str
    quantity: Decimal
    price: Decimal | None
    price_currency: str | None
    market_value_base_ccy: Decimal | None
    weight: Decimal | None
    unrealised_pnl_base_ccy: Decimal | None
    quality_status: str


class ReturnsSummary(ApiModel):
    frequency: str
    periods_per_year: int
    observation_count: int
    simple_cumulative_return: float | None
    geometric_annualised_return: float | None
    arithmetic_mean_return: float | None
    time_weighted_return: float | None
    money_weighted_return_xirr: float | None
    low_sample_warning: bool


class RiskSummary(ApiModel):
    annualised_volatility: float | None
    downside_deviation: float | None
    sharpe_ratio: float | None
    sortino_ratio: float | None
    max_drawdown: float | None
    current_drawdown: float | None
    max_drawdown_duration_days: int | None
    var_historical: float | None
    var_parametric: float | None
    var_monte_carlo: float | None
    cvar_historical: float | None
    hhi_concentration: float | None
    effective_number_of_holdings: float | None
    low_sample_warning: bool


class BenchmarkComparison(ApiModel):
    benchmark_id: uuid.UUID
    benchmark_symbol: str
    beta: float | None
    alpha_annualised: float | None
    tracking_error: float | None
    information_ratio: float | None
    active_return_annualised: float | None
    coverage_warning: bool


class RiskContribution(ApiModel):
    instrument_id: uuid.UUID
    symbol: str
    weight: float
    marginal_contribution_to_risk: float
    component_contribution_to_risk: float
    percent_contribution_to_risk: float


class AnalyticsRunResult(ApiModel):
    calculation_run_id: uuid.UUID
    portfolio_id: uuid.UUID
    as_of: datetime
    software_version: str
    base_currency: str
    nav: Decimal
    positions: list[PositionValuation]
    returns: ReturnsSummary
    risk: RiskSummary
    risk_contributions: list[RiskContribution]
    benchmark: BenchmarkComparison | None
    assumptions: dict
    warnings: list[str]
