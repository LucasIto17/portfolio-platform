import { Link, useParams } from "react-router-dom";
import { Banner, EmptyState, StatCard } from "../components/common";
import { formatNumber, formatPercent } from "../lib/format";
import { usePortfolioAnalytics } from "../lib/useAnalytics";

export function PerformancePage() {
  const { portfolioId } = useParams<{ portfolioId: string }>();
  if (!portfolioId) return null;
  return <PerformanceInner portfolioId={portfolioId} />;
}

function PerformanceInner({ portfolioId }: { portfolioId: string }) {
  const analytics = usePortfolioAnalytics(portfolioId);

  return (
    <div>
      <div className="topbar">
        <h1>Performance</h1>
        <button className="btn btn-primary" onClick={analytics.run} disabled={analytics.isRunning}>
          {analytics.isRunning ? "Running…" : "Run analytics"}
        </button>
      </div>

      {!analytics.result && (
        <EmptyState
          title="No analytics run yet"
          description="Run analytics from here or from the portfolio detail page to populate this dashboard."
        />
      )}

      {analytics.result && (
        <>
          {analytics.result.returns.low_sample_warning && (
            <Banner kind="warning">
              Fewer than 20 return observations are available — statistics below are based on a
              limited sample and should be interpreted cautiously.
            </Banner>
          )}
          {analytics.result.warnings.length > 0 && (
            <Banner kind="warning">
              {analytics.result.warnings.map((w) => (
                <div key={w}>{w}</div>
              ))}
            </Banner>
          )}

          <div className="card">
            <div className="card-title">
              <h2>Returns</h2>
              <span className="text-muted">
                {analytics.result.returns.frequency} · {analytics.result.returns.observation_count}{" "}
                observations
              </span>
            </div>
            <div className="grid grid-cols-4">
              <StatCard
                label="Cumulative return"
                value={formatPercent(analytics.result.returns.simple_cumulative_return)}
                tone={
                  (analytics.result.returns.simple_cumulative_return ?? 0) >= 0 ? "positive" : "negative"
                }
              />
              <StatCard
                label="Annualised return (geometric)"
                tooltip="Compounded annualised growth rate implied by the observed return series."
                value={formatPercent(analytics.result.returns.geometric_annualised_return)}
                tone={
                  (analytics.result.returns.geometric_annualised_return ?? 0) >= 0 ? "positive" : "negative"
                }
              />
              <StatCard
                label="Arithmetic mean return"
                value={formatPercent(analytics.result.returns.arithmetic_mean_return)}
              />
              <StatCard
                label="Time-weighted return"
                tooltip="Geometric link of sub-period returns; not distorted by cash-flow timing."
                value={formatPercent(analytics.result.returns.time_weighted_return)}
              />
            </div>
          </div>

          <div className="card">
            <div className="card-title">
              <h2>Holdings valuation</h2>
            </div>
            <div className="table-scroll">
              <table>
                <thead>
                  <tr>
                    <th>Symbol</th>
                    <th>Quantity</th>
                    <th>Price</th>
                    <th>Market value</th>
                    <th>Weight</th>
                    <th>Unrealised P&amp;L</th>
                  </tr>
                </thead>
                <tbody>
                  {analytics.result.positions.map((p) => (
                    <tr key={p.instrument_id}>
                      <td>{p.symbol}</td>
                      <td>{p.quantity}</td>
                      <td>{p.price ?? "—"}</td>
                      <td>{p.market_value_base_ccy ?? "—"}</td>
                      <td>{p.weight ? formatPercent(Number(p.weight)) : "—"}</td>
                      <td>{p.unrealised_pnl_base_ccy ?? "—"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          <p className="text-muted">
            NAV {formatNumber(Number(analytics.result.nav))} {analytics.result.base_currency} as of{" "}
            {new Date(analytics.result.as_of).toLocaleString()}. Software version{" "}
            {analytics.result.software_version}. See{" "}
            <Link to="/methodology">methodology & assumptions</Link> for definitions.
          </p>
        </>
      )}
    </div>
  );
}
