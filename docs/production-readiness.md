# Production-Readiness Ledger

Honest status per area. Updated as implementation proceeds in this repo.
Legend: **Implemented+tested** / **Implemented, needs external validation** /
**Scaffolded** (structure exists, logic stubbed) / **Not implemented** /
**Depends on licensed data / org controls**.

| Area | Status |
|---|---|
| Auth (register/login/JWT/refresh) | Implemented+tested |
| RBAC & org isolation | Implemented+tested |
| Portfolio CRUD, versioning | Implemented+tested |
| Positions (manual entry, CSV import) | Implemented+tested |
| Yahoo Finance price adapter + quality flags | Implemented, needs external validation (live network calls not exercised in CI, only mocked) |
| FRED macro adapter | Implemented, needs external validation |
| Valuation / weights / FX translation | Implemented+tested |
| Returns (simple/log/TWR/XIRR) | Implemented+tested |
| Risk (vol/Sharpe/Sortino/VaR/CVaR/drawdown/beta/TE) | Implemented+tested |
| Risk contribution (MCTR/CCTR) | Implemented+tested |
| Benchmark comparison | Implemented+tested |
| Snapshot persistence / calculation runs | Implemented+tested |
| CSV/Excel export | Implemented+tested |
| PDF export | Scaffolded (endpoint returns 501) |
| Optimisation engine (CVXPY) | Scaffolded (module + one objective implemented and tested: min-variance; others stubbed) |
| Efficient frontier | Scaffolded |
| Rebalancing / proposed trades | Scaffolded |
| Scenario / stress testing | Scaffolded |
| Macro dashboard UI | Scaffolded |
| Data-quality centre UI | Scaffolded (backend detection implemented; dedicated UI page is a placeholder) |
| Reporting centre (beyond CSV/Excel) | Scaffolded |
| Admin/permissions UI | Scaffolded |
| Audit log | Implemented+tested (backend); dedicated viewer UI scaffolded |
| Benchmark listing/selection (`GET /benchmarks`) | Implemented+tested |
| Frontend (React/TS/Vite vertical slice) | Implemented, **not executed in this environment** — no Node.js/npm was available in the sandbox this was built in, so `npm install`, `tsc`, `eslint`, and `vitest` were never actually run against this code. The code was written and manually reviewed for type/import correctness and cross-checked field-by-field against the backend's actual JSON serialization (e.g. `Decimal` fields confirmed to serialize as strings), but this is not a substitute for a real build. Run `npm install && npm run typecheck && npm run lint && npm run test` before trusting it. |
| Background jobs (Celery) | Implemented (price refresh task); broader job catalogue scaffolded |
| Caching (Redis) | Implemented for provider responses; result-caching partially implemented |
| Rate limiting | Implemented (auth + refresh endpoints) |
| Security headers / CORS | Implemented |
| Docker / Compose (dev) | Implemented, needs external validation — the sandbox this was built in had no Docker installed, so `docker build`/`docker compose up` were never actually run against these Dockerfiles/compose files |
| Docker Compose (prod) | Implemented, needs external validation on a real host (same caveat as above) |
| CI (lint/type/test/security) | Backend jobs implemented+tested locally (ruff/pytest/coverage all actually run); frontend and Docker-build CI jobs are implemented but unexecuted — see the frontend and Docker rows above |
| E2E test (principal journey through analytics + export) | Implemented+tested |
| Terraform / IaC | Not implemented (documented approach only) |
| OIDC/SSO federation | Not implemented (schema reserved) |
| Real-time quotes | Not implemented — depends on licensed data |
| Sector/geography/fundamental classification | Not implemented — depends on licensed data (fields nullable, never fabricated) |
| Bond/derivatives/private-asset analytics | Not implemented |
| Regulatory compliance (SOC2/GDPR/FINRA etc.) | Depends on organisational controls outside this codebase |
