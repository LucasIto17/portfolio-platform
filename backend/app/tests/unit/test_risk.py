import numpy as np
import pandas as pd
import pytest
from scipy import stats

from app.calc.risk import (
    alpha_annualised,
    beta,
    downside_deviation,
    effective_number_of_holdings,
    ensure_positive_semidefinite,
    herfindahl_hirschman_index,
    historical_cvar,
    historical_var,
    information_ratio,
    max_drawdown,
    parametric_var,
    risk_contributions,
    sharpe_ratio,
    sortino_ratio,
    tracking_error,
    volatility,
)


def test_volatility_matches_numpy_std_ddof1():
    returns = pd.Series([0.01, -0.02, 0.03, 0.00, -0.01])
    assert volatility(returns) == pytest.approx(np.std(returns.to_numpy(), ddof=1))


def test_downside_deviation_known_case():
    # MAR = 0. Shortfalls: -0.02, -0.01 (others are >= 0, contribute 0).
    returns = pd.Series([0.01, -0.02, 0.03, 0.00, -0.01])
    expected = np.sqrt((0.02**2 + 0.01**2) / 5)
    assert downside_deviation(returns, 0.0) == pytest.approx(expected)


def test_sharpe_ratio_closed_form():
    assert sharpe_ratio(0.12, 0.02, 0.20) == pytest.approx((0.12 - 0.02) / 0.20)


def test_sharpe_ratio_zero_vol_returns_none():
    assert sharpe_ratio(0.10, 0.02, 0.0) is None


def test_sortino_ratio_closed_form():
    assert sortino_ratio(0.12, 0.02, 0.10) == pytest.approx(1.0)


def test_max_drawdown_known_case():
    # Wealth path: 1 -> 1.10 -> 0.99 -> 1.05. Trough vs peak(1.10): 0.99/1.10-1
    returns = pd.Series([0.10, -0.10, 0.0606060606])
    dd = max_drawdown(returns)
    assert dd == pytest.approx(0.99 / 1.10 - 1, rel=1e-3)


def test_historical_var_matches_percentile():
    returns = pd.Series(np.linspace(-0.05, 0.05, 100))
    expected = -np.percentile(returns.to_numpy(), 5)
    assert historical_var(returns, 0.95) == pytest.approx(expected)


def test_historical_cvar_is_worse_than_var():
    rng = np.random.default_rng(1)
    returns = pd.Series(rng.normal(0, 0.02, 500))
    var = historical_var(returns, 0.95)
    cvar = historical_cvar(returns, 0.95)
    assert cvar >= var


def test_parametric_var_matches_gaussian_formula():
    returns = pd.Series([0.01, -0.02, 0.03, 0.00, -0.01, 0.02, -0.015])
    mu, sigma = returns.mean(), returns.std(ddof=1)
    z = stats.norm.ppf(0.05)
    expected = -(mu + z * sigma)
    assert parametric_var(returns, 0.95) == pytest.approx(expected)


def test_beta_of_series_with_itself_is_one():
    rng = np.random.default_rng(2)
    r = pd.Series(rng.normal(0, 0.01, 200))
    assert beta(r, r) == pytest.approx(1.0)


def test_beta_known_linear_relationship():
    bench = pd.Series([0.01, 0.02, -0.01, 0.03, 0.00])
    asset = bench * 2.0  # beta should be exactly 2
    assert beta(asset, bench) == pytest.approx(2.0)


def test_alpha_annualised_closed_form():
    assert alpha_annualised(0.15, 0.10, 1.2) == pytest.approx(0.15 - 1.2 * 0.10)


def test_tracking_error_zero_when_identical():
    r = pd.Series([0.01, 0.02, -0.01, 0.03])
    assert tracking_error(r, r, 252) == pytest.approx(0.0, abs=1e-9)


def test_information_ratio_none_when_no_tracking_error():
    r = pd.Series([0.01, 0.02, -0.01, 0.03])
    assert information_ratio(r, r, 252) is None


def test_risk_contributions_reconcile_to_total_volatility():
    cov = pd.DataFrame({"A": [0.04, 0.01], "B": [0.01, 0.09]}, index=["A", "B"])
    weights = pd.Series({"A": 0.5, "B": 0.5})
    contrib = risk_contributions(weights, cov)
    sigma_p = float(np.sqrt(weights.to_numpy() @ cov.to_numpy() @ weights.to_numpy()))
    assert contrib["component_contribution_to_risk"].sum() == pytest.approx(sigma_p, rel=1e-6)
    assert contrib["percent_contribution_to_risk"].sum() == pytest.approx(1.0, rel=1e-6)


def test_ensure_positive_semidefinite_passthrough_for_valid_matrix():
    cov = pd.DataFrame({"A": [0.04, 0.01], "B": [0.01, 0.09]}, index=["A", "B"])
    result, intensity = ensure_positive_semidefinite(cov)
    assert intensity == 0.0
    pd.testing.assert_frame_equal(result, cov)


def test_ensure_positive_semidefinite_regularises_invalid_matrix():
    # A matrix with a negative eigenvalue (not a valid covariance matrix).
    bad_cov = pd.DataFrame({"A": [1.0, 2.0], "B": [2.0, 1.0]}, index=["A", "B"])
    result, intensity = ensure_positive_semidefinite(bad_cov)
    assert intensity > 0.0
    eigenvalues = np.linalg.eigvalsh(result.to_numpy())
    assert eigenvalues.min() > 0


def test_hhi_and_effective_holdings_equal_weight_portfolio():
    weights = pd.Series([0.25, 0.25, 0.25, 0.25])
    assert herfindahl_hirschman_index(weights) == pytest.approx(0.25)
    assert effective_number_of_holdings(weights) == pytest.approx(4.0)


def test_hhi_concentrated_portfolio():
    weights = pd.Series([1.0])
    assert herfindahl_hirschman_index(weights) == pytest.approx(1.0)
    assert effective_number_of_holdings(weights) == pytest.approx(1.0)
