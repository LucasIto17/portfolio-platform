import { Link, useParams } from "react-router-dom";
import { Banner, EmptyState, StatCard } from "../components/common";
import { formatNumber, formatPercent } from "../lib/format";
import { usePortfolioAnalytics } from "../lib/useAnalytics";

export function RiskPage() {
  const { portfolioId } = useParams<{ portfolioId: string }>();
  if (!portfolioId) return null;
  return <RiskInner portfolioId={portfolioId} />;
}

function RiskInner({ portfolioId }: { portfolioId: string }) {
  const analytics = usePortfolioAnalytics(portfolioId);

  return (
    <div>
      <div className="topbar">
        <h1>Risk</h1>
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
          {analytics.result.risk.low_sample_warning && (
            <Banner kind="warning">
              Risk statistics (VaR/CVaR especially) are based on a limited number of observations —
              treat tail-risk figures as indicative only. See methodology for the minimum-sample
              threshold.
            </Banner>
          )}

          <div className="card">
            <div className="card-title">
              <h2>Risk summary</h2>
            </div>
            <div className="grid grid-cols-4">
              <StatCard label="Annualised volatility" value={formatPercent(analytics.result.risk.annualised_volatility)} />
              <StatCard label="Downside deviation" value={formatPercent(analytics.result.risk.downside_deviation)} />
              <StatCard
                label="Sharpe ratio"
                tooltip="Excess return over the risk-free rate, per unit of volatility."
                value={formatNumber(analytics.result.risk.sharpe_ratio)}
              />
              <StatCard label="Sortino ratio" value={formatNumber(analytics.result.risk.sortino_ratio)} />
              <StatCard
                label="Max drawdown"
                value={formatPercent(analytics.result.risk.max_drawdown)}
                tone="negative"
              />
              <StatCard label="Current drawdown" value={formatPercent(analytics.result.risk.current_drawdown)} />
              <StatCard
                label="Historical VaR (95%)"
                tooltip="Empirical quantile of the realised return distribution."
                value={formatPercent(analytics.result.risk.var_historical)}
              />
              <StatCard label="Historical CVaR (95%)" value={formatPercent(analytics.result.risk.cvar_historical)} />
              <StatCard label="Parametric VaR (95%)" value={formatPercent(analytics.result.risk.var_parametric)} />
              <StatCard
                label="Monte Carlo VaR (95%)"
                tooltip="Seeded simulation, not a substitute for the deterministic optimiser."
                value={formatPercent(analytics.result.risk.var_monte_carlo)}
              />
              <StatCard
                label="HHI concentration"
                value={formatNumber(analytics.result.risk.hhi_concentration, 3)}
              />
              <StatCard
                label="Effective number of holdings"
                value={formatNumber(analytics.result.risk.effective_number_of_holdings, 1)}
              />
            </div>
          </div>

          {analytics.result.benchmark && (
            <div className="card">
              <div className="card-title">
                <h2>Benchmark comparison — {analytics.result.benchmark.benchmark_symbol}</h2>
              </div>
              {analytics.result.benchmark.coverage_warning && (
                <Banner kind="warning">
                  Some dates were dropped when aligning portfolio and benchmark return series due to
                  incomplete coverage.
                </Banner>
              )}
              <div className="grid grid-cols-4">
                <StatCard label="Beta" value={formatNumber(analytics.result.benchmark.beta)} />
                <StatCard
                  label="Alpha (annualised)"
                  value={formatPercent(analytics.result.benchmark.alpha_annualised)}
                />
                <StatCard label="Tracking error" value={formatPercent(analytics.result.benchmark.tracking_error)} />
                <StatCard
                  label="Information ratio"
                  value={formatNumber(analytics.result.benchmark.information_ratio)}
                />
                <StatCard
                  label="Active return (annualised)"
                  value={formatPercent(analytics.result.benchmark.active_return_annualised)}
                />
              </div>
            </div>
          )}

          <div className="card">
            <div className="card-title">
              <h2>Risk contribution</h2>
            </div>
            {analytics.result.risk_contributions.length === 0 ? (
              <p className="text-muted">
                Not enough overlapping return history across positions to compute risk contributions.
              </p>
            ) : (
              <div className="table-scroll">
                <table>
                  <thead>
                    <tr>
                      <th>Symbol</th>
                      <th>Weight</th>
                      <th>Marginal contribution</th>
                      <th>Component contribution</th>
                      <th>% of total risk</th>
                    </tr>
                  </thead>
                  <tbody>
                    {analytics.result.risk_contributions.map((rc) => (
                      <tr key={rc.instrument_id}>
                        <td>{rc.symbol}</td>
                        <td>{formatPercent(rc.weight)}</td>
                        <td>{formatNumber(rc.marginal_contribution_to_risk, 4)}</td>
                        <td>{formatNumber(rc.component_contribution_to_risk, 4)}</td>
                        <td>{formatPercent(rc.percent_contribution_to_risk)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>

          <p className="text-muted">
            Confidence level, covariance estimator, and other assumptions used for this run are listed
            on the <Link to="/methodology">methodology & assumptions</Link> page.
          </p>
        </>
      )}
    </div>
  );
}
