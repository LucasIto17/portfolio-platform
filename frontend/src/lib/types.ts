export interface UserRead {
  id: string;
  email: string;
  full_name: string;
  organization_id: string;
  role_name: string;
  is_active: boolean;
}

export interface TokenPair {
  access_token: string;
  refresh_token: string;
  token_type: string;
}

export interface PortfolioListItem {
  id: string;
  name: string;
  base_currency: string;
  status: string;
  position_count: number;
  updated_at: string;
}

export interface PortfolioRead {
  id: string;
  organization_id: string;
  owner_user_id: string;
  name: string;
  description: string | null;
  base_currency: string;
  status: string;
  benchmark_id: string | null;
  allow_short_positions: boolean;
  created_at: string;
  updated_at: string;
}

export interface PortfolioVersionRead {
  id: string;
  version_number: number;
  change_reason: string | null;
  created_at: string;
}

export interface PositionRead {
  id: string;
  portfolio_id: string;
  instrument_id: string;
  symbol: string;
  quantity: string;
  purchase_price: string | null;
  target_weight: string | null;
  currency: string;
  opened_at: string | null;
}

export interface CsvImportRowError {
  row_number: number;
  message: string;
}

export interface CsvImportResult {
  imported_count: number;
  skipped_count: number;
  errors: CsvImportRowError[];
}

export interface BenchmarkRead {
  id: string;
  symbol: string;
  name: string;
  currency: string;
}

export interface InstrumentRead {
  id: string;
  symbol: string;
  name: string;
  asset_class: string;
  currency: string;
  sector: string | null;
  country: string | null;
  is_active: boolean;
}

export interface PositionValuation {
  instrument_id: string;
  symbol: string;
  quantity: string;
  price: string | null;
  price_currency: string | null;
  market_value_base_ccy: string | null;
  weight: string | null;
  unrealised_pnl_base_ccy: string | null;
  quality_status: string;
}

export interface ReturnsSummary {
  frequency: string;
  periods_per_year: number;
  observation_count: number;
  simple_cumulative_return: number | null;
  geometric_annualised_return: number | null;
  arithmetic_mean_return: number | null;
  time_weighted_return: number | null;
  money_weighted_return_xirr: number | null;
  low_sample_warning: boolean;
}

export interface RiskSummary {
  annualised_volatility: number | null;
  downside_deviation: number | null;
  sharpe_ratio: number | null;
  sortino_ratio: number | null;
  max_drawdown: number | null;
  current_drawdown: number | null;
  max_drawdown_duration_days: number | null;
  var_historical: number | null;
  var_parametric: number | null;
  var_monte_carlo: number | null;
  cvar_historical: number | null;
  hhi_concentration: number | null;
  effective_number_of_holdings: number | null;
  low_sample_warning: boolean;
}

export interface BenchmarkComparison {
  benchmark_id: string;
  benchmark_symbol: string;
  beta: number | null;
  alpha_annualised: number | null;
  tracking_error: number | null;
  information_ratio: number | null;
  active_return_annualised: number | null;
  coverage_warning: boolean;
}

export interface RiskContribution {
  instrument_id: string;
  symbol: string;
  weight: number;
  marginal_contribution_to_risk: number;
  component_contribution_to_risk: number;
  percent_contribution_to_risk: number;
}

export interface AnalyticsRunResult {
  calculation_run_id: string;
  portfolio_id: string;
  as_of: string;
  software_version: string;
  base_currency: string;
  nav: string;
  positions: PositionValuation[];
  returns: ReturnsSummary;
  risk: RiskSummary;
  risk_contributions: RiskContribution[];
  benchmark: BenchmarkComparison | null;
  assumptions: Record<string, unknown>;
  warnings: string[];
}
