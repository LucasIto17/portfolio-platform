# Portfolio Management Platform — Specification (Phase A)

Status: living document. This is the authoritative spec referenced by the codebase.
It is written for a professional/institutional analytical tool. **It is not** an
execution management system, a regulated investment adviser, an official
books-and-records system, or a source of guaranteed real-time exchange data.

## 1. Functional requirements (MVP scope, this repo's vertical slice = bold)

- **Auth**: register/login (email+password, hashed with bcrypt), JWT access +
  refresh tokens, organisation-scoped data isolation, RBAC (admin, portfolio_manager,
  analyst, risk_reviewer, read_only).
- **Portfolios**: **create/edit/save**, duplicate, archive, list, compare. Versioned
  (every save creates an immutable `portfolio_version` row).
- **Positions**: **add via ticker/quantity/market value/target weight/purchase
  price/currency**, CSV import, manual holdings table edit, validation (duplicate
  instrument, negative quantity without short permission, unknown ticker, currency
  mismatch, stale price).
- **Market/macro data**: **Yahoo Finance adapter (yfinance)** for prices/OHLCV/
  dividends/splits/metadata; **FRED adapter** (keyless CSV + optional API key) for
  macro series. Both behind provider-neutral interfaces.
- **Analytics**: **valuation, weights, returns (simple/log, TWR, XIRR), risk
  (vol, Sharpe, Sortino, VaR/CVaR, drawdown, beta, tracking error), benchmark
  comparison**.
- **Optimisation**: min-variance, max-Sharpe, target-return, target-vol, risk
  parity, equal-weight/inverse-vol baselines, constraints (long-only, bounds,
  group/sector caps, turnover, cash), diagnostics (solver status, turnover,
  concentration).
- **Efficient frontier**, Monte Carlo simulation (seeded).
- **Rebalancing**: drift vs. target, tolerance bands, proposed trades, cash
  residual, reconciliation.
- **Scenario/stress testing**: historical replay + hypothetical factor shocks.
- **Macro dashboard**: FRED series with latest value, change, z-score, freshness.
- **Data-quality centre**: missing/stale/duplicate/extreme-return detection,
  status surfaced on analytics.
- **Reporting**: **CSV/Excel export in the vertical slice**; PDF export scaffolded
  for Phase D.
- **Audit log**: portfolio changes, optimisation runs, exports, permission
  changes, manual overrides.

## 2. Non-functional requirements

- Reproducibility: every displayed number traceable to portfolio version +
  market-data snapshot + methodology + software version.
- Multi-tenant isolation enforced at the query layer (organisation_id filter in
  every repository method, never left to the caller).
- No silent data fabrication: missing prices are surfaced as `MISSING`/`STALE`,
  never coerced to 0 or forward-filled beyond a documented, disclosed threshold.
- All monetary/quantity persisted values use `NUMERIC(20,6)` (SQLAlchemy
  `Numeric`), never `float`, in the database. Floats are only used transiently
  inside NumPy/pandas calculation code, converted at the boundary.
- API responses are versioned (`/api/v1`), documented via OpenAPI
  (FastAPI auto-generates this; see `/docs` when running).
- Horizontal scalability boundary (documented, not built): a single Postgres +
  single Redis is sufficient to ~10k portfolios / ~50 concurrent users before
  read replicas or job-queue sharding are needed.

## 3. Key financial assumptions (see `docs/methodology.md` for full detail)

- Base currency defaults to USD per-portfolio, configurable per portfolio.
- Returns: simple daily returns from adjusted close by default; user can switch
  to unadjusted (price-return) explicitly, with a UI disclosure of the
  difference from total return.
- Risk-free rate: FRED `DGS3MO` (3-month T-bill) by default, overridable.
- Annualisation: `sqrt(252)` for daily vol, `(1+r)^252 - 1` for geometric
  annualised return; both the trading-day count and the convention are
  configurable and always displayed alongside the number.
- VaR/CVaR: historical (empirical quantile), parametric (Gaussian), and Monte
  Carlo (seeded, default seed=42, 10,000 paths), all at a configurable
  confidence level (default 95%).
- Missing data policy: gaps ≤ 3 trading days are forward-filled with a
  `quality_status=WARNING` flag; longer gaps block the affected calculation
  with an explicit error, never silently fill with zero.
- Look-ahead bias: all point-in-time calculations select `observation_date <=
  as_of_date`; no calculation may read data with a later observation date.

## 4. System architecture

```mermaid
flowchart LR
    subgraph Client
        FE[React + TS + Vite SPA]
    end
    subgraph Edge
        NGINX[Nginx reverse proxy / TLS]
    end
    subgraph Backend[FastAPI application]
        API[API layer - routers]
        SVC[Application/service layer]
        ENGINE[Calculation engine - pure functions]
        OPT[Optimisation engine - CVXPY/SciPy]
        PROV[Provider abstraction layer]
        AUTH[Auth and RBAC]
    end
    subgraph Data
        PG[(PostgreSQL)]
        REDIS[(Redis - cache and broker)]
    end
    subgraph Workers
        CELERY[Celery workers]
        BEAT[Celery beat scheduler]
    end
    subgraph External
        YF[Yahoo Finance]
        FRED[FRED]
    end

    FE -->|HTTPS/JSON| NGINX --> API
    API --> AUTH
    API --> SVC --> ENGINE
    SVC --> OPT
    SVC --> PROV
    PROV --> YF
    PROV --> FRED
    SVC --> PG
    SVC --> REDIS
    CELERY --> PROV
    CELERY --> PG
    CELERY --> REDIS
    BEAT --> CELERY
```

Layering rule enforced by code review / CI import-linter (Phase D): `api` may
import `services`; `services` may import `calc`, `providers`, `models`; `calc`
imports nothing from `api`/`services`/`db`. This keeps financial logic testable
in isolation and out of route handlers.

## 5. Database entity model (see `docs/erd.md` for the Mermaid ER diagram)

Core tables implemented in the vertical slice: `organizations`, `users`,
`roles`, `portfolios`, `portfolio_versions`, `instruments`, `instrument_identifiers`,
`positions`, `cash_balances`, `price_observations`, `fx_observations`,
`benchmarks`, `portfolio_snapshots`, `calculation_runs`, `audit_events`,
`data_quality_incidents`.

Scaffolded (models defined, full business logic in Phase D): `accounts`
(sleeves), `transactions`, `corporate_actions`, `macro_observations`,
`optimisation_runs`, `scenario_definitions`, `scenario_results`,
`rebalancing_proposals`, `proposed_trades`, `reports`, `alerts`.

## 6. API contract (v1, prefix `/api/v1`)

```
POST   /auth/register
POST   /auth/login
POST   /auth/refresh
GET    /users/me

GET    /portfolios
POST   /portfolios
GET    /portfolios/{id}
PATCH  /portfolios/{id}
POST   /portfolios/{id}/duplicate
POST   /portfolios/{id}/archive
GET    /portfolios/{id}/versions

POST   /portfolios/{id}/positions
GET    /portfolios/{id}/positions
PATCH  /positions/{id}
DELETE /positions/{id}
POST   /portfolios/{id}/positions/import-csv

POST   /portfolios/{id}/refresh-prices
GET    /instruments/search?q=

POST   /portfolios/{id}/analytics/run     -> calculation_run
GET    /calculation-runs/{id}

GET    /benchmarks
POST   /portfolios/{id}/analytics/run?benchmark_id=...

GET    /portfolios/{id}/export?format=csv|xlsx

GET    /health/live
GET    /health/ready
```

Optimisation, scenario, rebalancing, macro, reporting, admin routes are
specified in `docs/api-phase-d.md` and scaffolded as stub routers returning
`501 Not Implemented` with a clear message, so the OpenAPI contract is visible
today without misrepresenting what runs.

## 7. Page / user-flow map

1. Sign-in → 2. Portfolio list → 3. Construction workspace → 4. Holdings &
   exposures → 5. Performance dashboard → 6. Risk dashboard → 7. Optimisation
   lab → 8. Efficient frontier → 9. Scenario/stress testing → 10. Rebalancing
   → 11. Macro dashboard → 12. Data-quality centre → 13. Report centre →
   14. Admin/permissions → 15. Methodology & assumptions.
   Pages 1–6 and 15 are implemented in the vertical slice frontend; 7–14 are
   scaffolded as routed placeholder pages describing what will render there.

## 8. Calculation methodology — summary (full detail in `docs/methodology.md`)

Valuation → simple/log/cumulative returns → TWR/XIRR → annualised vol,
Sharpe, Sortino, VaR/CVaR (historical/parametric/Monte Carlo), max drawdown,
beta/alpha/tracking error vs. benchmark. All formulas are implemented as pure,
unit-tested functions in `backend/app/calc/`, independent of the web framework.

## 9. Data-provider strategy

`MarketDataProvider`, `InstrumentReferenceProvider`, `FXDataProvider`,
`MacroDataProvider`, `BenchmarkDataProvider` are abstract interfaces
(`backend/app/providers/base.py`). Implemented adapters: `YahooFinanceProvider`
(prices, OHLCV, dividends, splits, metadata) and `FREDProvider` (macro series,
keyless CSV + optional `FRED_API_KEY`). See `docs/data-providers.md` for the
migration path to a licensed vendor (Bloomberg/LSEG/Polygon/Tiingo/etc.) —
no portfolio or calculation code references `yfinance` or `fred` directly;
everything goes through the interfaces via dependency injection.

## 10. Security model — summary (full detail in `docs/security.md`)

JWT (HS256 dev / RS256-ready) access+refresh, bcrypt password hashing,
organisation_id enforced in every repository query, RBAC via FastAPI
dependencies, CORS allow-list from env, security headers middleware, rate
limiting (Redis token bucket) on auth and provider-refresh endpoints, audit
log for mutating actions, secrets only via environment variables /
`.env` (gitignored), dependency scanning via `pip-audit` + `npm audit` in CI.

## 11. Testing strategy

Unit tests for every function in `calc/` against closed-form/reference values;
integration tests for provider adapters (mocked HTTP), API endpoints, and DB
repositories; end-to-end test for the principal user journey
(register → portfolio → positions → analytics → export). CI runs
ruff+mypy+pytest+coverage (backend) and eslint+tsc+vitest (frontend).

## 12. Deployment plan

Local: `docker compose up` (Postgres, Redis, backend, worker, beat, frontend,
nginx). Production: separate `docker-compose.prod.yml`, images built via CI,
deployed to a single mainstream cloud VM or container service (documented for
Fly.io/AWS ECS/DigitalOcean App Platform in `docs/deployment.md`), Postgres as
managed service, secrets via platform secret manager, TLS via managed
load balancer or Nginx + Let's Encrypt.

## 13. Phased backlog

- **MVP (this submission, Phase C vertical slice)**: auth, portfolio CRUD,
  CSV/manual positions, Yahoo price ingestion with quality flags, valuation/
  returns/risk/benchmark analytics, snapshot persistence, CSV/Excel export,
  audit log, tests, Docker, CI.
- **Professional (Phase D, scaffolded + partially implemented in this
  submission where noted)**: optimisation engine, efficient frontier,
  rebalancing engine, scenario/stress testing, macro dashboard, data-quality
  centre UI, PDF reports.
- **Enterprise (not implemented, documented only)**: OIDC/SSO federation,
  multi-region deployment, Black-Litterman UI, real-time streaming quotes,
  approval workflows for manual overrides, Terraform IaC.
- **Cannot responsibly be supported on free data alone**: true real-time/
  Level-1 quotes, official corporate-actions feeds with SLA, bond/derivatives
  pricing, licensed sector/fundamental classification (GICS etc. requires a
  license — the app leaves sector/geography fields nullable rather than
  inventing values).

## 14. Honesty ledger (updated as implementation proceeds)

See `docs/production-readiness.md` for the per-area status table required by
the acceptance criteria.
