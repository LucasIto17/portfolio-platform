import { Banner } from "../components/common";

export function MethodologyPage() {
  return (
    <div>
      <h1>Methodology & assumptions</h1>
      <Banner kind="info">
        This platform is an analytical / decision-support tool. It is not an execution management
        system, a regulated investment adviser, an official books-and-records system, or a source of
        guaranteed real-time exchange data. Full detail lives in{" "}
        <code>docs/methodology.md</code>, <code>docs/data-providers.md</code>, and{" "}
        <code>docs/production-readiness.md</code> in the repository.
      </Banner>

      <div className="card">
        <h2>Data sources</h2>
        <p>
          Prices, dividends, and splits are sourced from <strong>Yahoo Finance</strong> (via{" "}
          <code>yfinance</code>) for development and non-critical use — delayed/unofficial, not
          institution-grade. Macro series are sourced from <strong>FRED</strong> (keyless CSV, or the
          official API when <code>FRED_API_KEY</code> is configured). Every observation carries
          provider, retrieval timestamp, timezone, adjustment status, and a quality status (
          <em>valid / warning / stale / incomplete / failed / overridden</em>).
        </p>
      </div>

      <div className="card">
        <h2>Returns</h2>
        <ul>
          <li>Simple daily return computed on sorted, deduplicated, timezone-normalised prices.</li>
          <li>Geometric (annualised) return is the headline figure; arithmetic mean is also shown.</li>
          <li>
            Time-weighted return (TWR) and money-weighted return (XIRR) answer different questions —
            fund performance vs. investor experience — and are shown separately where available.
          </li>
          <li>
            Portfolio return series in this build combine each position&apos;s own return history using
            <strong> current weights held constant</strong> over the lookback window (a documented
            simplification versus a full transaction-weighted historical reconstruction).
          </li>
        </ul>
      </div>

      <div className="card">
        <h2>Risk</h2>
        <ul>
          <li>Volatility uses sample standard deviation (ddof=1), annualised by √(periods/year).</li>
          <li>
            Sortino&apos;s downside deviation divides by the full sample count, not just the count of
            shortfalls below the minimum acceptable return.
          </li>
          <li>
            VaR/CVaR are computed three ways — historical (empirical quantile), parametric (Gaussian),
            and Monte Carlo (seeded, reproducible) — and flagged with a low-sample warning below 60
            observations.
          </li>
          <li>
            Covariance matrices are checked for positive semi-definiteness and automatically
            shrinkage-regularised (with the applied intensity disclosed) before use.
          </li>
          <li>Risk contributions (marginal/component/percentage) reconcile to total portfolio volatility by construction.</li>
        </ul>
      </div>

      <div className="card">
        <h2>Missing-data policy</h2>
        <p>
          Gaps of 1–3 trading days are forward-filled with a warning; gaps beyond that block the
          affected calculation rather than silently filling with zero. Missing FX rates block
          valuation for the affected position rather than assuming currency parity.
        </p>
      </div>

      <div className="card">
        <h2>What is scaffolded vs. implemented</h2>
        <p>
          Optimisation, efficient frontier, rebalancing, scenario/stress testing, the macro dashboard,
          and PDF reporting are scaffolded in this build (routes and API contracts exist; full business
          logic is Phase D). See <code>docs/production-readiness.md</code> for the complete,
          per-area status ledger.
        </p>
      </div>
    </div>
  );
}
