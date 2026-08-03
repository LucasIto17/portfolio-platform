"""Return calculations. Pure functions, no I/O, no framework dependencies —
see docs/methodology.md for the definitions implemented here.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

PERIODS_PER_YEAR = {"daily": 252, "weekly": 52, "monthly": 12, "quarterly": 4, "annual": 1}


class UnsortedPriceSeriesError(ValueError):
    pass


def _validate_price_series(prices: pd.Series) -> pd.Series:
    """Guard against the single most common source of silently-wrong return
    calculations: computing returns on a series that isn't sorted and
    deduplicated by date. Raises rather than silently sorting, so a caller
    with a genuine data pipeline bug finds out immediately.
    """
    if prices.index.has_duplicates:
        raise UnsortedPriceSeriesError("Price series contains duplicate observation dates")
    if not prices.index.is_monotonic_increasing:
        raise UnsortedPriceSeriesError("Price series is not sorted by observation date ascending")
    if (prices <= 0).any():
        raise ValueError("Price series contains non-positive values")
    return prices


def compute_simple_returns(prices: pd.Series) -> pd.Series:
    prices = _validate_price_series(prices)
    return prices.pct_change().dropna()


def compute_log_returns(prices: pd.Series) -> pd.Series:
    prices = _validate_price_series(prices)
    return np.log(prices / prices.shift(1)).dropna()


def cumulative_return(simple_returns: pd.Series) -> float:
    if len(simple_returns) == 0:
        return 0.0
    return float(np.prod(1.0 + simple_returns.to_numpy()) - 1.0)


def arithmetic_mean_return(simple_returns: pd.Series) -> float:
    if len(simple_returns) == 0:
        return 0.0
    return float(simple_returns.mean())


def geometric_mean_return(simple_returns: pd.Series) -> float:
    """Per-period geometric mean; annualise separately with `annualise_return`."""
    n = len(simple_returns)
    if n == 0:
        return 0.0
    growth = float(np.prod(1.0 + simple_returns.to_numpy()))
    if growth <= 0:
        raise ValueError("Cumulative growth factor is non-positive; geometric mean is undefined")
    return growth ** (1.0 / n) - 1.0


def annualise_return(period_return: float, periods_per_year: int) -> float:
    return (1.0 + period_return) ** periods_per_year - 1.0


def annualise_volatility(period_volatility: float, periods_per_year: int) -> float:
    return period_volatility * np.sqrt(periods_per_year)


def contribution_to_return(
    weights_beginning_of_period: pd.DataFrame, asset_returns: pd.DataFrame
) -> pd.Series:
    """Contribution_i = sum_t(w_i,t-1 * r_i,t). By construction this reconciles
    to total portfolio return within floating point tolerance — asserted in
    tests/unit/test_returns.py.
    """
    aligned_weights, aligned_returns = weights_beginning_of_period.align(
        asset_returns, join="inner"
    )
    return (aligned_weights * aligned_returns).sum(axis=0)


def time_weighted_return(
    sub_period_returns: pd.Series,
) -> float:
    """TWR = geometric link of returns for sub-periods broken at each external
    cash-flow date. Caller is responsible for constructing `sub_period_returns`
    such that each entry already excludes the distorting effect of an
    external contribution/withdrawal within that sub-period.
    """
    return cumulative_return(sub_period_returns)


def xirr(cash_flows: list[tuple[pd.Timestamp, float]], guess: float = 0.1) -> float | None:
    """Money-weighted return via Newton-Raphson with a bisection fallback.

    `cash_flows` is a list of (date, amount) where contributions are negative
    and the ending value / withdrawals are positive. Returns None if no root
    is found (e.g. all cash flows have the same sign).
    """
    if len(cash_flows) < 2:
        return None
    dates = [d for d, _ in cash_flows]
    amounts = np.array([a for _, a in cash_flows], dtype=float)
    if np.all(amounts >= 0) or np.all(amounts <= 0):
        return None
    t0 = dates[0]
    years = np.array([(d - t0).days / 365.0 for d in dates])

    def npv(rate: float) -> float:
        return float(np.sum(amounts / (1.0 + rate) ** years))

    def dnpv(rate: float) -> float:
        return float(np.sum(-years * amounts / (1.0 + rate) ** (years + 1.0)))

    rate = guess
    for _ in range(100):
        f = npv(rate)
        fprime = dnpv(rate)
        if abs(fprime) < 1e-12:
            break
        new_rate = rate - f / fprime
        if not np.isfinite(new_rate) or new_rate <= -0.999999:
            break
        if abs(new_rate - rate) < 1e-10:
            return float(new_rate)
        rate = new_rate

    # Bisection fallback over a wide, sane range for robustness.
    lo, hi = -0.999, 10.0
    f_lo, f_hi = npv(lo), npv(hi)
    if f_lo * f_hi > 0:
        return None
    for _ in range(200):
        mid = (lo + hi) / 2
        f_mid = npv(mid)
        if abs(f_mid) < 1e-8:
            return float(mid)
        if f_lo * f_mid < 0:
            hi = mid
        else:
            lo, f_lo = mid, f_mid
    return float((lo + hi) / 2)
