"""Risk analytics. Pure functions — see docs/methodology.md for definitions
and conventions (ddof, annualisation, MAR, etc).
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats

MIN_OBSERVATIONS_FOR_TAIL_RISK = 60


def volatility(returns: pd.Series) -> float:
    return float(returns.std(ddof=1)) if len(returns) > 1 else 0.0


def downside_deviation(returns: pd.Series, min_acceptable_return: float = 0.0) -> float:
    """Sortino's original convention: square only the shortfalls below MAR,
    but divide by the FULL sample count (not just the count of shortfalls).
    """
    n = len(returns)
    if n == 0:
        return 0.0
    shortfall = np.minimum(returns.to_numpy() - min_acceptable_return, 0.0)
    return float(np.sqrt(np.sum(shortfall**2) / n))


def sharpe_ratio(
    annualised_return: float, annualised_rf: float, annualised_vol: float
) -> float | None:
    if annualised_vol == 0:
        return None
    return (annualised_return - annualised_rf) / annualised_vol


def sortino_ratio(
    annualised_return: float, annualised_rf: float, annualised_downside_deviation: float
) -> float | None:
    if annualised_downside_deviation == 0:
        return None
    return (annualised_return - annualised_rf) / annualised_downside_deviation


def wealth_index(returns: pd.Series, starting_value: float = 1.0) -> pd.Series:
    return starting_value * (1.0 + returns).cumprod()


def drawdown_series(returns: pd.Series) -> pd.Series:
    wealth = wealth_index(returns)
    running_max = wealth.cummax()
    return wealth / running_max - 1.0


def max_drawdown(returns: pd.Series) -> float:
    dd = drawdown_series(returns)
    return float(dd.min()) if len(dd) else 0.0


def current_drawdown(returns: pd.Series) -> float:
    dd = drawdown_series(returns)
    return float(dd.iloc[-1]) if len(dd) else 0.0


def max_drawdown_duration_days(returns: pd.Series) -> int | None:
    dd = drawdown_series(returns)
    if len(dd) == 0:
        return None
    trough_idx = dd.idxmin()
    wealth = wealth_index(returns)
    peak_value = wealth.loc[:trough_idx].max()
    peak_idx = wealth.loc[:trough_idx][wealth.loc[:trough_idx] == peak_value].index[-1]
    return int((trough_idx - peak_idx).days)


def historical_var(returns: pd.Series, confidence: float = 0.95) -> float:
    if len(returns) == 0:
        return 0.0
    return float(-np.percentile(returns.to_numpy(), (1 - confidence) * 100))


def historical_cvar(returns: pd.Series, confidence: float = 0.95) -> float:
    if len(returns) == 0:
        return 0.0
    var_threshold = -historical_var(returns, confidence)
    tail = returns[returns <= var_threshold]
    if len(tail) == 0:
        return float(-var_threshold)
    return float(-tail.mean())


def parametric_var(returns: pd.Series, confidence: float = 0.95) -> float:
    if len(returns) == 0:
        return 0.0
    mu = float(returns.mean())
    sigma = float(returns.std(ddof=1))
    z = float(stats.norm.ppf(1 - confidence))
    return float(-(mu + z * sigma))


def monte_carlo_var(
    returns: pd.Series,
    confidence: float = 0.95,
    n_paths: int = 10_000,
    seed: int = 42,
) -> float:
    if len(returns) == 0:
        return 0.0
    mu = float(returns.mean())
    sigma = float(returns.std(ddof=1))
    rng = np.random.default_rng(seed)
    simulated = rng.normal(mu, sigma, size=n_paths)
    return float(-np.percentile(simulated, (1 - confidence) * 100))


def is_low_sample(returns: pd.Series) -> bool:
    return len(returns) < MIN_OBSERVATIONS_FOR_TAIL_RISK


def sample_covariance(returns_df: pd.DataFrame) -> pd.DataFrame:
    return returns_df.cov(ddof=1)


def ewma_covariance(returns_df: pd.DataFrame, halflife: float = 20.0) -> pd.DataFrame:
    return returns_df.ewm(halflife=halflife).cov(pairwise=True).iloc[-len(returns_df.columns) :]


def shrinkage_covariance(
    returns_df: pd.DataFrame, shrinkage_intensity: float | None = None
) -> pd.DataFrame:
    """Ledoit-Wolf-style shrinkage toward a scaled identity (constant-variance,
    zero-correlation) target. If `shrinkage_intensity` is None, a simple
    heuristic (0.2) is used rather than the full analytic optimum — adequate
    for regularising a matrix for optimisation, documented as a simplification
    versus the full Ledoit-Wolf (2004) closed-form estimator.
    """
    sample_cov = returns_df.cov(ddof=1)
    n = sample_cov.shape[0]
    avg_var = np.trace(sample_cov.to_numpy()) / n
    target = np.eye(n) * avg_var
    intensity = shrinkage_intensity if shrinkage_intensity is not None else 0.2
    shrunk = (1 - intensity) * sample_cov.to_numpy() + intensity * target
    return pd.DataFrame(shrunk, index=sample_cov.index, columns=sample_cov.columns)


def ensure_positive_semidefinite(
    cov: pd.DataFrame, max_shrinkage: float = 0.5
) -> tuple[pd.DataFrame, float]:
    """Returns (possibly shrunk covariance, applied shrinkage intensity).
    Never silently feeds an invalid matrix to the optimiser (see
    docs/methodology.md, "Covariance / beta / tracking error").
    """
    values = cov.to_numpy()
    eigenvalues = np.linalg.eigvalsh(values)
    if eigenvalues.min() > 1e-10:
        return cov, 0.0
    intensity = 0.1
    while intensity <= max_shrinkage:
        shrunk = shrinkage_covariance(cov, shrinkage_intensity=intensity)
        if np.linalg.eigvalsh(shrunk.to_numpy()).min() > 1e-10:
            return shrunk, intensity
        intensity += 0.1
    raise ValueError("Covariance matrix could not be regularised to positive semi-definite")


def beta(asset_returns: pd.Series, benchmark_returns: pd.Series) -> float | None:
    aligned = pd.concat([asset_returns, benchmark_returns], axis=1, join="inner").dropna()
    if len(aligned) < 2:
        return None
    cov = float(aligned.iloc[:, 0].cov(aligned.iloc[:, 1]))
    var_b = float(aligned.iloc[:, 1].var(ddof=1))
    if var_b == 0:
        return None
    return cov / var_b


def alpha_annualised(
    portfolio_annualised_return: float, benchmark_annualised_return: float, beta_value: float
) -> float:
    return portfolio_annualised_return - beta_value * benchmark_annualised_return


def tracking_error(
    portfolio_returns: pd.Series, benchmark_returns: pd.Series, periods_per_year: int
) -> float | None:
    aligned = pd.concat([portfolio_returns, benchmark_returns], axis=1, join="inner").dropna()
    if len(aligned) < 2:
        return None
    active = aligned.iloc[:, 0] - aligned.iloc[:, 1]
    return float(active.std(ddof=1) * np.sqrt(periods_per_year))


def information_ratio(
    portfolio_returns: pd.Series, benchmark_returns: pd.Series, periods_per_year: int
) -> float | None:
    aligned = pd.concat([portfolio_returns, benchmark_returns], axis=1, join="inner").dropna()
    if len(aligned) < 2:
        return None
    active = aligned.iloc[:, 0] - aligned.iloc[:, 1]
    te = tracking_error(portfolio_returns, benchmark_returns, periods_per_year)
    if te is None or te == 0:
        return None
    return float(active.mean() * periods_per_year / te)


def risk_contributions(weights: pd.Series, cov: pd.DataFrame) -> pd.DataFrame:
    """Marginal / component / percentage contribution to risk. By
    construction sum(component) == portfolio_sigma — asserted in
    tests/unit/test_risk.py within 1e-6 relative tolerance.
    """
    w = weights.reindex(cov.index).to_numpy()
    sigma_p = float(np.sqrt(w @ cov.to_numpy() @ w))
    marginal = np.zeros_like(w) if sigma_p == 0 else (cov.to_numpy() @ w) / sigma_p
    component = w * marginal
    percent = component / sigma_p if sigma_p != 0 else np.zeros_like(component)
    return pd.DataFrame(
        {
            "weight": w,
            "marginal_contribution_to_risk": marginal,
            "component_contribution_to_risk": component,
            "percent_contribution_to_risk": percent,
        },
        index=cov.index,
    )


def herfindahl_hirschman_index(weights: pd.Series) -> float:
    return float(np.sum(np.square(weights.to_numpy())))


def effective_number_of_holdings(weights: pd.Series) -> float:
    hhi = herfindahl_hirschman_index(weights)
    return float(1.0 / hhi) if hhi > 0 else 0.0
