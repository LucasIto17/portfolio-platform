# Calculation Methodology & Numerical Conventions

This document is the single source of truth for every formula implemented in
`backend/app/calc/`. If code and this document disagree, the document wins and
the code has a bug — file it as such.

## Prices and adjustments

- `adj_close` (dividend/split adjusted) is used for **total return** series by
  default. `close` (unadjusted) is used for **price return** series. The UI
  always labels which one is shown.
- Corporate actions (splits, dividends) are sourced from the provider's
  adjusted-close series rather than re-derived manually in the vertical slice;
  Phase D adds an explicit corporate-actions ledger for auditable
  reconstruction independent of provider adjustment logic.

## Returns

- Simple daily return: `r_t = P_t / P_{t-1} - 1` computed on **sorted,
  deduplicated, timezone-normalised** observation dates. Calculating returns
  on unsorted data is a defect, not a valid shortcut, and is explicitly guarded
  against in `calc/returns.py::compute_simple_returns`.
- Log return: `ln(P_t / P_{t-1})`, used for aggregation across time (sums)
  but converted back to simple returns before any cross-sectional (portfolio)
  aggregation, since log returns are not directly weight-additive across assets.
- Cumulative return: `prod(1 + r_t) - 1` over the window.
- Arithmetic mean return vs geometric mean return are both exposed; geometric
  (CAGR-style) is the default headline number because arithmetic mean
  overstates expected compounded growth.
- Annualisation: `mu_annual = (1 + mu_period)^(periods_per_year) - 1` for
  geometric; `sigma_annual = sigma_period * sqrt(periods_per_year)` for
  volatility. `periods_per_year` defaults to 252 (daily), 52 (weekly), 12
  (monthly) and is always shown next to the number.
- Money-weighted return (XIRR): Newton-Raphson / Brent root-find on the NPV of
  dated cash flows (contributions negative, withdrawals/ending value positive),
  implemented in `calc/returns.py::xirr`.
- Time-weighted return (TWR): geometric link of sub-period returns broken at
  each external cash flow date, which removes the distorting effect of cash
  flow timing that XIRR is sensitive to. Both are computed and both are shown,
  since they answer different questions (fund performance vs. investor
  experience).
- Benchmark-relative / active return: `r_p - r_b` per period; contribution to
  return uses beginning-of-period weights (`w_i,t-1 * r_i,t`), which reconciles
  by construction to total portfolio return within floating-point tolerance
  (`1e-9` relative).

## Risk-free rate & benchmark alignment

- Risk-free rate defaults to FRED `DGS3MO`, converted from annualised percent
  to a per-period rate matching the return frequency in use
  (`(1+rf_annual)^(1/periods_per_year) - 1`).
- Benchmark return series are aligned to portfolio dates via inner join on
  `observation_date`; any date present in one series but not the other is
  dropped and reported as a coverage warning rather than filled.

## Volatility, Sharpe, Sortino

- `sigma = stdev(returns, ddof=1)` (sample standard deviation, Bessel-corrected)
  annualised as above.
- `Sharpe = (mu_annual - rf_annual) / sigma_annual`.
- Downside deviation uses a minimum-acceptable-return (MAR) threshold
  (default 0, configurable) and only squares returns below MAR, dividing by
  the **full** sample count (Sortino's original convention), documented
  explicitly since dividing by the downside-count-only is a common but
  different variant we do not use.
- `Sortino = (mu_annual - rf_annual) / downside_deviation_annual`.

## Drawdown

- Running maximum of the cumulative wealth index; drawdown at `t` =
  `wealth_t / running_max_t - 1`. Max drawdown = min over the series.
  Duration = trading days from peak to trough; recovery duration = trading
  days from trough back to the prior peak level (nullable if not yet
  recovered as of the calculation date).

## VaR / CVaR (Expected Shortfall)

- Historical: empirical quantile of the realised return distribution at
  `(1 - confidence)`.
- Parametric (Gaussian): `mu + z * sigma` using the period mean/stdev and the
  normal quantile `z` for the configured confidence.
- Monte Carlo: `n_simulations` (default 10,000) draws from a Gaussian (or
  Student-t, configurable) fitted to historical mean/covariance, seeded with a
  configurable seed (default 42) for reproducibility; **never** presented as a
  substitute for the deterministic optimiser.
- CVaR/Expected Shortfall: mean of returns at or below the VaR threshold.
- All VaR/CVaR figures require a minimum of 60 observations; below that the
  API returns the figures **with** a `low_sample_warning=true` flag rather
  than suppressing them, so the caller can decide whether to display a banner.

## Covariance / beta / tracking error

- Sample covariance (`ddof=1`) is the default estimator; exponentially
  weighted (halflife configurable) and Ledoit-Wolf shrinkage estimators are
  provided as alternatives in `calc/risk.py`. Before use in optimisation, the
  covariance matrix is checked for positive semi-definiteness and, if it
  fails, shrinkage regularisation is applied automatically with a disclosed
  shrinkage intensity — the app never feeds an invalid matrix to the solver.
- `beta = Cov(r_p, r_b) / Var(r_b)`; `alpha = mu_p_annual - beta * mu_b_annual`
  (annualised, not the raw regression intercept, to keep units interpretable).
- Tracking error = `stdev(r_p - r_b) * sqrt(periods_per_year)`.
- Information ratio = `mean(r_p - r_b) * periods_per_year / tracking_error`.

## Risk contribution

- Marginal contribution to risk (MCTR) for asset `i`:
  `(Sigma w)_i / sigma_p`. Component contribution (CCTR) = `w_i * MCTR_i`.
  Percentage contribution = `CCTR_i / sigma_p`. By construction
  `sum(CCTR_i) = sigma_p`; this identity is asserted in unit tests within
  `1e-6` relative tolerance.

## FX translation

- All position market values are converted to the portfolio's base currency
  using the FX observation dated on or before the valuation date (never a
  later rate). Missing FX rates block valuation for the affected position with
  an explicit error rather than assuming parity.

## Concentration

- Herfindahl-Hirschman Index: `sum(w_i^2)` over portfolio weights (0–1 scale,
  not the x10,000 convention used in antitrust economics — documented in code).
- Effective number of holdings: `1 / HHI`.

## Rounding & tolerances

- Weights must sum to `1.0 ± 1e-6` (long-only, fully invested) before being
  accepted as valid; positions display to 4 decimal places, currency amounts
  to 2 decimal places (or the currency's minor-unit convention), quantities to
  6 decimal places to support fractional shares.

## Missing-data policy (normative)

| Gap length | Behaviour |
|---|---|
| 0 trading days | `quality_status = VALID` |
| 1–3 trading days | forward-fill, `quality_status = WARNING`, incident logged |
| > 3 trading days | calculation blocked for the affected instrument, `quality_status = STALE`, incident logged, portfolio-level result flagged incomplete |
| Never | fill with `0` |

## Trading calendars & timezones

- Observation dates are stored as `date` (no time component) with a `timezone`
  provenance field recording the exchange's local timezone at capture time.
  Cross-exchange portfolios are aligned on the union of trading calendars; a
  date is only used in a cross-asset calculation if used it is present for the
  instruments/benchmark being compared, otherwise it's dropped with a coverage
  warning (see benchmark alignment above) — never assumed to be a holiday-implied
  carry-forward beyond the 3-day gap policy above.
