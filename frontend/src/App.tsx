import type { ReactNode } from "react";
import { Navigate, Route, Routes } from "react-router-dom";
import { Layout } from "./components/Layout";
import { PhaseDPlaceholder } from "./components/PhaseDPlaceholder";
import { useAuth } from "./lib/auth";
import { LoginPage } from "./pages/LoginPage";
import { MethodologyPage } from "./pages/MethodologyPage";
import { PerformancePage } from "./pages/PerformancePage";
import { PortfolioDetailPage } from "./pages/PortfolioDetailPage";
import { PortfolioListPage } from "./pages/PortfolioListPage";
import { PortfolioNewPage } from "./pages/PortfolioNewPage";
import { RegisterPage } from "./pages/RegisterPage";
import { RiskPage } from "./pages/RiskPage";

function ProtectedRoute({ children }: { children: ReactNode }) {
  const { user, isLoading } = useAuth();
  if (isLoading) return null;
  if (!user) return <Navigate to="/login" replace />;
  return <Layout>{children}</Layout>;
}

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route path="/register" element={<RegisterPage />} />

      <Route path="/" element={<Navigate to="/portfolios" replace />} />
      <Route
        path="/portfolios"
        element={
          <ProtectedRoute>
            <PortfolioListPage />
          </ProtectedRoute>
        }
      />
      <Route
        path="/portfolios/new"
        element={
          <ProtectedRoute>
            <PortfolioNewPage />
          </ProtectedRoute>
        }
      />
      <Route
        path="/portfolios/:portfolioId"
        element={
          <ProtectedRoute>
            <PortfolioDetailPage />
          </ProtectedRoute>
        }
      />
      <Route
        path="/portfolios/:portfolioId/performance"
        element={
          <ProtectedRoute>
            <PerformancePage />
          </ProtectedRoute>
        }
      />
      <Route
        path="/portfolios/:portfolioId/risk"
        element={
          <ProtectedRoute>
            <RiskPage />
          </ProtectedRoute>
        }
      />

      <Route
        path="/methodology"
        element={
          <ProtectedRoute>
            <MethodologyPage />
          </ProtectedRoute>
        }
      />

      <Route
        path="/optimisation"
        element={
          <ProtectedRoute>
            <PhaseDPlaceholder
              title="Optimisation laboratory"
              description="Constrained portfolio optimisation (min-variance, max-Sharpe, target-return/vol, risk parity, Black-Litterman) with full diagnostics."
              plannedFeatures={[
                "Objective selection with solver status and diagnostics",
                "Long-only / bounds / group / sector / turnover constraints",
                "Expected-return model selection (historical, EWMA, CAPM, BL, user-supplied)",
                "Sensitivity analysis to assumptions",
              ]}
            />
          </ProtectedRoute>
        }
      />
      <Route
        path="/efficient-frontier"
        element={
          <ProtectedRoute>
            <PhaseDPlaceholder
              title="Efficient frontier"
              description="Interactive frontier with current portfolio, benchmark, min-variance, max-Sharpe and equal-weight reference points."
              plannedFeatures={[
                "Hoverable expected return / volatility / weights per frontier point",
                "Configurable constraints",
                "Downloadable results",
              ]}
            />
          </ProtectedRoute>
        }
      />
      <Route
        path="/scenarios"
        element={
          <ProtectedRoute>
            <PhaseDPlaceholder
              title="Scenario & stress testing"
              description="Historical replay and hypothetical factor-shock scenarios with position-level contribution."
              plannedFeatures={[
                "Curated historical stress-period templates",
                "User-defined equity/rate/credit/FX/vol shocks",
                "Position contribution and exposure-channel breakdown",
              ]}
            />
          </ProtectedRoute>
        }
      />
      <Route
        path="/rebalancing"
        element={
          <ProtectedRoute>
            <PhaseDPlaceholder
              title="Rebalancing workspace"
              description="Drift vs. target weights, tolerance bands, and a proposed trade list (not connected to execution)."
              plannedFeatures={[
                "Threshold- and calendar-based rebalancing",
                "Pre-/post-trade weights and turnover",
                "Trade reconciliation against predicted holdings and cash",
              ]}
            />
          </ProtectedRoute>
        }
      />
      <Route
        path="/macro"
        element={
          <ProtectedRoute>
            <PhaseDPlaceholder
              title="Macroeconomic dashboard"
              description="FRED series alongside portfolio metrics, with latest value, change, and standardised percentile."
              plannedFeatures={[
                "Curated, configurable macro-series catalogue",
                "Portfolio-vs-macro-regime analytical (non-causal) comparisons",
                "Data freshness and release-date disclosure",
              ]}
            />
          </ProtectedRoute>
        }
      />
      <Route
        path="/data-quality"
        element={
          <ProtectedRoute>
            <PhaseDPlaceholder
              title="Data-quality centre"
              description="Dedicated view over the data_quality_incidents already recorded by the backend during price refresh and analytics runs."
              plannedFeatures={[
                "Missing/stale/duplicate/extreme-return incident feed",
                "Provider status and circuit-breaker state",
                "Manual override workflow with required reason and audit trail",
              ]}
            />
          </ProtectedRoute>
        }
      />
      <Route
        path="/reports"
        element={
          <ProtectedRoute>
            <PhaseDPlaceholder
              title="Report centre"
              description="Beyond the CSV/Excel export already available from a portfolio's detail page: scheduled and PDF reports."
              plannedFeatures={[
                "Server-rendered PDF reports with methodology notes",
                "Scheduled report generation",
                "Report history and re-download",
              ]}
            />
          </ProtectedRoute>
        }
      />
      <Route
        path="/admin"
        element={
          <ProtectedRoute>
            <PhaseDPlaceholder
              title="Administration & permissions"
              description="Organisation user management, role assignment, and audit-log viewer."
              plannedFeatures={[
                "User invite / role assignment UI",
                "Audit-event viewer and filtering",
                "Organisation-level settings",
              ]}
            />
          </ProtectedRoute>
        }
      />

      <Route path="*" element={<Navigate to="/portfolios" replace />} />
    </Routes>
  );
}
