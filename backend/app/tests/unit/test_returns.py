import numpy as np
import pandas as pd
import pytest

from app.calc.returns import (
    UnsortedPriceSeriesError,
    annualise_return,
    annualise_volatility,
    arithmetic_mean_return,
    compute_log_returns,
    compute_simple_returns,
    contribution_to_return,
    cumulative_return,
    geometric_mean_return,
    xirr,
)


def _dates(n: int) -> pd.DatetimeIndex:
    return pd.date_range("2024-01-01", periods=n, freq="D")


def test_simple_returns_closed_form():
    prices = pd.Series([100.0, 110.0, 99.0], index=_dates(3))
    returns = compute_simple_returns(prices)
    assert returns.iloc[0] == pytest.approx(0.10)
    assert returns.iloc[1] == pytest.approx(-0.10)


def test_simple_returns_rejects_unsorted():
    prices = pd.Series([100.0, 110.0, 99.0], index=[_dates(3)[2], _dates(3)[0], _dates(3)[1]])
    with pytest.raises(UnsortedPriceSeriesError):
        compute_simple_returns(prices)


def test_simple_returns_rejects_duplicates():
    idx = pd.DatetimeIndex(["2024-01-01", "2024-01-01", "2024-01-02"])
    prices = pd.Series([100.0, 100.0, 101.0], index=idx)
    with pytest.raises(UnsortedPriceSeriesError):
        compute_simple_returns(prices)


def test_cumulative_return_closed_form():
    # 10% then -10%: (1.10)*(0.90) - 1 = -0.01
    returns = pd.Series([0.10, -0.10])
    assert cumulative_return(returns) == pytest.approx(-0.01)


def test_geometric_vs_arithmetic_mean():
    returns = pd.Series([0.10, -0.10])
    assert arithmetic_mean_return(returns) == pytest.approx(0.0)
    # geometric mean = sqrt(0.99) - 1
    assert geometric_mean_return(returns) == pytest.approx(np.sqrt(0.99) - 1)


def test_annualise_return_known_value():
    # 1% monthly compounded 12 times = 1.01^12 - 1
    assert annualise_return(0.01, 12) == pytest.approx(1.01**12 - 1)


def test_annualise_volatility_known_value():
    assert annualise_volatility(0.02, 252) == pytest.approx(0.02 * np.sqrt(252))


def test_log_returns_sum_equals_log_cumulative():
    prices = pd.Series([100.0, 105.0, 98.0, 110.0], index=_dates(4))
    log_returns = compute_log_returns(prices)
    total_log_return = log_returns.sum()
    assert total_log_return == pytest.approx(np.log(110.0 / 100.0))


def test_contribution_to_return_reconciles_to_total():
    dates = _dates(3)
    weights = pd.DataFrame({"A": [0.6, 0.6, 0.6], "B": [0.4, 0.4, 0.4]}, index=dates)
    asset_returns = pd.DataFrame({"A": [0.01, 0.02, -0.01], "B": [0.00, 0.01, 0.02]}, index=dates)
    contributions = contribution_to_return(weights, asset_returns)
    portfolio_return_per_period = (weights * asset_returns).sum(axis=1)
    assert contributions.sum() == pytest.approx(portfolio_return_per_period.sum(), abs=1e-9)


def test_xirr_closed_form_matches_known_annual_rate():
    # Invest 1000 at t0, receive 1100 exactly one year later => 10% XIRR.
    cash_flows = [
        (pd.Timestamp("2023-01-01"), -1000.0),
        (pd.Timestamp("2024-01-01"), 1100.0),
    ]
    result = xirr(cash_flows)
    assert result == pytest.approx(0.10, abs=1e-4)


def test_xirr_returns_none_for_same_sign_flows():
    cash_flows = [
        (pd.Timestamp("2023-01-01"), 1000.0),
        (pd.Timestamp("2024-01-01"), 1100.0),
    ]
    assert xirr(cash_flows) is None


def test_xirr_multiple_cash_flows_reference_value():
    # Reference computed independently with numpy-financial-style bisection:
    # -1000 at t0, -500 at t=0.5y, +1700 at t=1y.
    cash_flows = [
        (pd.Timestamp("2023-01-01"), -1000.0),
        (pd.Timestamp("2023-07-02"), -500.0),
        (pd.Timestamp("2024-01-01"), 1700.0),
    ]
    result = xirr(cash_flows)
    assert result is not None
    # Verify by NPV back-substitution instead of a hard-coded magic number.
    t0 = cash_flows[0][0]
    npv = sum(cf / (1 + result) ** ((d - t0).days / 365.0) for d, cf in cash_flows)
    assert npv == pytest.approx(0.0, abs=1e-4)
