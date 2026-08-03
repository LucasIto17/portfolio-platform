"""Wires the calc engine to persisted portfolio/position/price data and
produces a reproducible `AnalyticsRunResult`. See docs/methodology.md for
every formula referenced here.

Key documented simplification (vertical slice): the portfolio return series
is built by combining each instrument's own historical return series using
the portfolio's CURRENT weights held constant over the lookback window
("constant-weight backtest"), rather than reconstructing weights on every
historical date from a full transaction ledger. This is disclosed in the
response's `assumptions` and `warnings` fields — it is not hidden.
"""

from __future__ import annotations

import uuid
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

import pandas as pd
from sqlalchemy.orm import Session

from app import __version__ as SOFTWARE_VERSION
from app.calc import returns as calc_returns
from app.calc import risk as calc_risk
from app.calc.returns import PERIODS_PER_YEAR
from app.models.calculation import CalculationRun, PortfolioSnapshot
from app.models.enums import PriceField
from app.models.instrument import Benchmark
from app.models.portfolio import Portfolio
from app.providers.base import BenchmarkDataProvider, MacroDataProvider, MarketDataProvider
from app.schemas.analytics import (
    AnalyticsRunRequest,
    AnalyticsRunResult,
    BenchmarkComparison,
    PositionValuation,
    ReturnsSummary,
    RiskContribution,
    RiskSummary,
)
from app.services import market_data_service

DEFAULT_LOOKBACK_DAYS = 3 * 365


def run_analytics(
    db: Session,
    portfolio: Portfolio,
    user_id: uuid.UUID,
    market_provider: MarketDataProvider,
    benchmark_provider: BenchmarkDataProvider,
    macro_provider: MacroDataProvider,
    request: AnalyticsRunRequest,
) -> AnalyticsRunResult:
    warnings: list[str] = []
    end_date = request.end_date or date.today()
    start_date = request.start_date or (end_date - timedelta(days=DEFAULT_LOOKBACK_DAYS))
    periods_per_year = PERIODS_PER_YEAR[request.frequency]

    if not portfolio.positions:
        raise ValueError("Portfolio has no positions; cannot run analytics")

    # --- Per-position valuation (point-in-time, as of end_date) ---
    position_valuations: list[PositionValuation] = []
    return_series_by_symbol: dict[str, pd.Series] = {}
    market_values: dict[str, Decimal] = {}

    for position in portfolio.positions:
        instrument = position.instrument
        try:
            market_data_service.refresh_prices(
                db, market_provider, instrument.id, instrument.symbol, start_date, end_date
            )
        except Exception as exc:  # noqa: BLE001 - provider failure degrades to cached data, not a hard stop
            warnings.append(f"Price refresh failed for {instrument.symbol}: {exc}")

        price, price_ccy, obs_date, quality = market_data_service.get_latest_price_with_quality(
            db, instrument.id, end_date, field=PriceField.CLOSE
        )

        market_value = None
        if price is not None and price_ccy == portfolio.base_currency:
            market_value = position.quantity * Decimal(str(price))
            market_values[instrument.symbol] = market_value
        elif price is not None:
            warnings.append(
                f"{instrument.symbol} priced in {price_ccy}, base currency is "
                f"{portfolio.base_currency}; FX conversion not available in this run, "
                "position excluded from NAV"
            )

        if quality in ("stale", "failed", "incomplete"):
            warnings.append(f"{instrument.symbol}: price quality is '{quality}' as of {end_date}")

        position_valuations.append(
            PositionValuation(
                instrument_id=instrument.id,
                symbol=instrument.symbol,
                quantity=position.quantity,
                price=Decimal(str(price)) if price is not None else None,
                price_currency=price_ccy,
                market_value_base_ccy=market_value,
                weight=None,  # filled in below once NAV is known
                unrealised_pnl_base_ccy=(
                    (position.quantity * (Decimal(str(price)) - position.purchase_price))
                    if price is not None and position.purchase_price is not None
                    else None
                ),
                quality_status=quality,
            )
        )

        price_series = market_data_service.get_price_series(
            db, instrument.id, start_date, end_date, field=PriceField.ADJ_CLOSE
        )
        if len(price_series) >= 2:
            return_series_by_symbol[instrument.symbol] = calc_returns.compute_simple_returns(
                price_series
            )
        else:
            warnings.append(
                f"{instrument.symbol}: insufficient price history for return calculation"
            )

    nav = sum(market_values.values(), Decimal("0"))
    if nav > 0:
        for pv in position_valuations:
            if pv.market_value_base_ccy is not None:
                pv.weight = (pv.market_value_base_ccy / nav).quantize(Decimal("0.00000001"))

    # --- Portfolio return series via constant current-weight combination ---
    weights = {symbol: float(mv / nav) for symbol, mv in market_values.items() if nav > 0}
    returns_df = pd.DataFrame(return_series_by_symbol).dropna(how="all")
    common_index_returns_df = returns_df.dropna(how="any") if not returns_df.empty else returns_df
    coverage_dropped = len(returns_df) - len(common_index_returns_df)
    if coverage_dropped > 0:
        warnings.append(
            f"{coverage_dropped} date(s) dropped from the joint return series due to "
            "incomplete coverage across positions"
        )

    weight_vector = pd.Series(dtype=float)
    if not common_index_returns_df.empty and weights:
        weight_vector = pd.Series({s: weights.get(s, 0.0) for s in common_index_returns_df.columns})
        portfolio_returns = (common_index_returns_df * weight_vector).sum(axis=1)
    else:
        portfolio_returns = pd.Series(dtype=float)
        warnings.append(
            "Unable to construct a portfolio return series (no overlapping priced history)"
        )

    low_sample = calc_risk.is_low_sample(portfolio_returns) or len(portfolio_returns) < 20

    returns_summary = _build_returns_summary(
        portfolio_returns, request.frequency, periods_per_year, low_sample
    )
    risk_summary = _build_risk_summary(
        portfolio_returns,
        weight_vector,
        macro_provider,
        request,
        periods_per_year,
        low_sample,
        end_date,
    )
    risk_contributions = _build_risk_contributions(
        common_index_returns_df, weights, position_valuations
    )

    benchmark_result = None
    benchmark_id = request.benchmark_id or portfolio.benchmark_id
    if benchmark_id is not None:
        benchmark_result = _build_benchmark_comparison(
            db,
            benchmark_id,
            benchmark_provider,
            portfolio_returns,
            start_date,
            end_date,
            periods_per_year,
            warnings,
        )

    assumptions = {
        "start_date": start_date.isoformat(),
        "end_date": end_date.isoformat(),
        "frequency": request.frequency,
        "periods_per_year": periods_per_year,
        "risk_free_series": request.risk_free_series,
        "var_confidence": request.var_confidence,
        "monte_carlo_paths": request.monte_carlo_paths,
        "monte_carlo_seed": request.monte_carlo_seed,
        "covariance_estimator": request.covariance_estimator,
        "min_acceptable_return": request.min_acceptable_return,
        "portfolio_return_methodology": (
            "constant current-weight combination of each instrument's own return series "
            "(not a full transaction-weighted historical reconstruction)"
        ),
        "base_currency": portfolio.base_currency,
    }

    now = datetime.now(UTC)
    calculation_run = CalculationRun(
        portfolio_id=portfolio.id,
        benchmark_id=benchmark_id,
        requested_by=user_id,
        parameters=assumptions,
        results={
            "nav": str(nav),
            "returns": returns_summary.model_dump(mode="json"),
            "risk": risk_summary.model_dump(mode="json"),
        },
        warnings=warnings,
        software_version=SOFTWARE_VERSION,
        as_of=now,
    )
    db.add(calculation_run)
    db.flush()

    snapshot = PortfolioSnapshot(
        portfolio_id=portfolio.id,
        calculation_run_id=calculation_run.id,
        positions_json={"positions": [pv.model_dump(mode="json") for pv in position_valuations]},
        nav=nav,
        base_currency=portfolio.base_currency,
        as_of=now,
    )
    db.add(snapshot)
    db.flush()

    return AnalyticsRunResult(
        calculation_run_id=calculation_run.id,
        portfolio_id=portfolio.id,
        as_of=now,
        software_version=SOFTWARE_VERSION,
        base_currency=portfolio.base_currency,
        nav=nav,
        positions=position_valuations,
        returns=returns_summary,
        risk=risk_summary,
        risk_contributions=risk_contributions,
        benchmark=benchmark_result,
        assumptions=assumptions,
        warnings=warnings,
    )


def _build_returns_summary(
    portfolio_returns: pd.Series, frequency: str, periods_per_year: int, low_sample: bool
) -> ReturnsSummary:
    if portfolio_returns.empty:
        return ReturnsSummary(
            frequency=frequency,
            periods_per_year=periods_per_year,
            observation_count=0,
            simple_cumulative_return=None,
            geometric_annualised_return=None,
            arithmetic_mean_return=None,
            time_weighted_return=None,
            money_weighted_return_xirr=None,
            low_sample_warning=True,
        )
    cumulative = calc_returns.cumulative_return(portfolio_returns)
    geo_mean = calc_returns.geometric_mean_return(portfolio_returns)
    return ReturnsSummary(
        frequency=frequency,
        periods_per_year=periods_per_year,
        observation_count=len(portfolio_returns),
        simple_cumulative_return=cumulative,
        geometric_annualised_return=calc_returns.annualise_return(geo_mean, periods_per_year),
        arithmetic_mean_return=calc_returns.arithmetic_mean_return(portfolio_returns),
        time_weighted_return=calc_returns.time_weighted_return(portfolio_returns),
        # XIRR requires transaction cash-flow history; see Transaction model (Phase D).
        money_weighted_return_xirr=None,
        low_sample_warning=low_sample,
    )


def _build_risk_summary(
    portfolio_returns: pd.Series,
    weight_vector: pd.Series,
    macro_provider: MacroDataProvider,
    request: AnalyticsRunRequest,
    periods_per_year: int,
    low_sample: bool,
    end_date: date,
) -> RiskSummary:
    if portfolio_returns.empty:
        return RiskSummary(
            annualised_volatility=None,
            downside_deviation=None,
            sharpe_ratio=None,
            sortino_ratio=None,
            max_drawdown=None,
            current_drawdown=None,
            max_drawdown_duration_days=None,
            var_historical=None,
            var_parametric=None,
            var_monte_carlo=None,
            cvar_historical=None,
            hhi_concentration=None,
            effective_number_of_holdings=None,
            low_sample_warning=True,
        )

    vol = calc_risk.volatility(portfolio_returns)
    annualised_vol = calc_returns.annualise_volatility(vol, periods_per_year)
    downside_dev = calc_risk.downside_deviation(portfolio_returns, request.min_acceptable_return)
    annualised_downside = calc_returns.annualise_volatility(downside_dev, periods_per_year)
    geo_mean = calc_returns.geometric_mean_return(portfolio_returns)
    annualised_return = calc_returns.annualise_return(geo_mean, periods_per_year)

    rf_annual = _fetch_risk_free_rate(macro_provider, request.risk_free_series, end_date)

    hhi = calc_risk.herfindahl_hirschman_index(weight_vector) if len(weight_vector) else None
    effective_n = (
        calc_risk.effective_number_of_holdings(weight_vector) if len(weight_vector) else None
    )

    return RiskSummary(
        annualised_volatility=annualised_vol,
        downside_deviation=annualised_downside,
        sharpe_ratio=calc_risk.sharpe_ratio(annualised_return, rf_annual, annualised_vol),
        sortino_ratio=calc_risk.sortino_ratio(annualised_return, rf_annual, annualised_downside),
        max_drawdown=calc_risk.max_drawdown(portfolio_returns),
        current_drawdown=calc_risk.current_drawdown(portfolio_returns),
        max_drawdown_duration_days=calc_risk.max_drawdown_duration_days(portfolio_returns),
        var_historical=calc_risk.historical_var(portfolio_returns, request.var_confidence),
        var_parametric=calc_risk.parametric_var(portfolio_returns, request.var_confidence),
        var_monte_carlo=calc_risk.monte_carlo_var(
            portfolio_returns,
            request.var_confidence,
            request.monte_carlo_paths,
            request.monte_carlo_seed,
        ),
        cvar_historical=calc_risk.historical_cvar(portfolio_returns, request.var_confidence),
        hhi_concentration=hhi,
        effective_number_of_holdings=effective_n,
        low_sample_warning=low_sample,
    )


def _build_risk_contributions(
    returns_df: pd.DataFrame,
    weights: dict[str, float],
    position_valuations: list[PositionValuation],
) -> list[RiskContribution]:
    if returns_df.empty or not weights or len(returns_df.columns) < 1:
        return []
    cov = calc_risk.sample_covariance(returns_df)
    cov, _shrinkage = calc_risk.ensure_positive_semidefinite(cov)
    weight_series = pd.Series({s: weights.get(s, 0.0) for s in cov.index})
    contributions = calc_risk.risk_contributions(weight_series, cov)

    symbol_to_instrument_id = {pv.symbol: pv.instrument_id for pv in position_valuations}
    results = []
    for symbol, row in contributions.iterrows():
        if symbol not in symbol_to_instrument_id:
            continue
        results.append(
            RiskContribution(
                instrument_id=symbol_to_instrument_id[symbol],
                symbol=symbol,
                weight=float(row["weight"]),
                marginal_contribution_to_risk=float(row["marginal_contribution_to_risk"]),
                component_contribution_to_risk=float(row["component_contribution_to_risk"]),
                percent_contribution_to_risk=float(row["percent_contribution_to_risk"]),
            )
        )
    return results


def _build_benchmark_comparison(
    db: Session,
    benchmark_id: uuid.UUID,
    benchmark_provider: BenchmarkDataProvider,
    portfolio_returns: pd.Series,
    start_date: date,
    end_date: date,
    periods_per_year: int,
    warnings: list[str],
) -> BenchmarkComparison | None:
    benchmark = db.query(Benchmark).filter(Benchmark.id == benchmark_id).one_or_none()
    if benchmark is None or portfolio_returns.empty:
        return None

    try:
        levels = benchmark_provider.get_historical_levels(benchmark.symbol, start_date, end_date)
    except Exception as exc:  # noqa: BLE001
        warnings.append(f"Benchmark data unavailable for {benchmark.symbol}: {exc}")
        return None

    closes = [o for o in levels if o.field == "close"]
    if len(closes) < 2:
        warnings.append(f"Insufficient benchmark history for {benchmark.symbol}")
        return None

    bench_series = pd.Series(
        [o.value for o in closes], index=pd.DatetimeIndex([o.observation_date for o in closes])
    ).sort_index()
    bench_series = bench_series[~bench_series.index.duplicated(keep="last")]
    bench_returns = calc_returns.compute_simple_returns(bench_series)

    aligned = pd.concat([portfolio_returns, bench_returns], axis=1, join="inner").dropna()
    coverage_warning = len(aligned) < min(len(portfolio_returns), len(bench_returns))

    beta_value = calc_risk.beta(portfolio_returns, bench_returns)
    portfolio_geo = calc_returns.annualise_return(
        calc_returns.geometric_mean_return(portfolio_returns), periods_per_year
    )
    bench_geo = calc_returns.annualise_return(
        calc_returns.geometric_mean_return(bench_returns), periods_per_year
    )
    alpha = (
        calc_risk.alpha_annualised(portfolio_geo, bench_geo, beta_value)
        if beta_value is not None
        else None
    )

    return BenchmarkComparison(
        benchmark_id=benchmark.id,
        benchmark_symbol=benchmark.symbol,
        beta=beta_value,
        alpha_annualised=alpha,
        tracking_error=calc_risk.tracking_error(portfolio_returns, bench_returns, periods_per_year),
        information_ratio=calc_risk.information_ratio(
            portfolio_returns, bench_returns, periods_per_year
        ),
        active_return_annualised=(portfolio_geo - bench_geo),
        coverage_warning=coverage_warning,
    )


def _fetch_risk_free_rate(
    macro_provider: MacroDataProvider, series_code: str, end_date: date
) -> float:
    try:
        observations = macro_provider.get_series_observations(
            series_code, end_date - timedelta(days=30), end_date
        )
    except Exception:
        return 0.0
    if not observations:
        return 0.0
    latest = max(observations, key=lambda o: o.observation_date)
    return latest.value / 100.0
