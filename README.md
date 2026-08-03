# Portfolio Platform

A portfolio construction, analytics, optimisation, monitoring, and reporting
platform for professional investment users.

**This is an analytical / decision-support system.** It is not an execution
management system, a regulated investment adviser, an official
books-and-records system, or a source of guaranteed real-time exchange data.
See [`docs/production-readiness.md`](docs/production-readiness.md) for an
honest, per-area status of what is implemented, scaffolded, or not built.

## Live prototype

[`streamlit_app.py`](streamlit_app.py) is a single-file, rapid-prototype
companion deployed on Streamlit Community Cloud — no login, no persistence,
no database; it reimplements the same valuation/return/risk conventions
against live Yahoo Finance data for a quick, shareable demo. It exists
because Streamlit Cloud can only run one Python script and can't host this
platform's real architecture (FastAPI + Postgres + Redis) — see
`docs/production-readiness.md` for how the two relate. The full platform's
own deployment path (Render, via [`render.yaml`](render.yaml)) is documented
in [`docs/deployment.md`](docs/deployment.md).

## What's here (Phase C vertical slice + Phase D scaffolding)

- **Auth & RBAC**: register/login/JWT, organisation isolation, 5 roles.
- **Portfolios**: create/edit/duplicate/archive, versioned on every save.
- **Positions**: manual entry (quantity/market value/target weight) + CSV import.
- **Market data**: Yahoo Finance adapter (dev-grade) with retries, caching,
  circuit breaker, schema validation, quality flags. FRED macro adapter.
- **Analytics**: valuation, weights, returns (simple/TWR/XIRR), risk
  (vol/Sharpe/Sortino/VaR/CVaR/drawdown/beta/tracking error), risk
  contribution, benchmark comparison — all point-in-time, no look-ahead.
- **Reporting**: CSV/Excel export with full provenance (data-as-of,
  generated-at, software version, methodology assumptions).
- **Audit log** on every mutating action.
- Optimisation, efficient frontier, rebalancing, scenarios, macro dashboard,
  PDF reports: **scaffolded** (routes/schema exist; see production-readiness.md).

## Architecture

See [`docs/specification.md`](docs/specification.md) for the full spec
(functional/non-functional requirements, entity model, API contract,
methodology, security model, testing strategy) and
[`docs/erd.md`](docs/erd.md) for the entity-relationship diagram. System
diagram:

```mermaid
flowchart LR
    FE[React SPA] --> NGINX[Nginx] --> API[FastAPI]
    API --> SVC[Services] --> ENGINE[calc/ engine]
    SVC --> PROV[Providers] --> YF[Yahoo Finance]
    PROV --> FRED[FRED]
    SVC --> PG[(PostgreSQL)]
    SVC --> REDIS[(Redis)]
    CELERY[Celery workers] --> PROV
    CELERY --> PG
```

## Quickstart

```bash
cp .env.example .env
docker compose up --build
docker compose exec backend alembic upgrade head
docker compose exec backend python scripts/seed.py
```

Backend: http://localhost:8000/docs · Frontend: http://localhost:5173

Demo login: `demo@acme-demo-capital.com` / `demo-password-change-me`

Full instructions (including running without Docker): [`docs/deployment.md`](docs/deployment.md).

## Repository layout

```
backend/    FastAPI app: api/ services/ calc/ providers/ models/ workers/ tests/
frontend/   React + TypeScript + Vite SPA
docs/       specification, methodology, security, runbook, deployment, ERD
nginx/      reverse-proxy config for production
.github/    CI workflow
```

## Testing

Backend: `cd backend && pytest app/tests --cov=app` (76 unit/integration/e2e
tests, all passing against a hermetic in-memory SQLite DB with a fake market
data provider — no real network calls in the suite). Frontend: `cd frontend &&
npm run test`.

**Caveats from the environment this was built in**: it had neither Node.js
nor Docker installed, so while the *backend* was fully built, linted,
type-checked and test-executed (76/76 passing, see above), the *frontend*
code and both Dockerfiles/`docker-compose*.yml` were written and reviewed but
never actually run (`npm install`, `docker build`, `docker compose up`). Treat
those as needing a first real run before relying on them — see
[`docs/production-readiness.md`](docs/production-readiness.md).

## Documentation index

- [`docs/specification.md`](docs/specification.md) — requirements, architecture, backlog
- [`docs/erd.md`](docs/erd.md) — entity-relationship diagram
- [`docs/methodology.md`](docs/methodology.md) — every formula and convention used
- [`docs/data-providers.md`](docs/data-providers.md) — provider strategy & licensed-vendor migration path
- [`docs/security.md`](docs/security.md) — security model
- [`docs/runbook.md`](docs/runbook.md) — operational runbook
- [`docs/deployment.md`](docs/deployment.md) — deployment guide
- [`docs/production-readiness.md`](docs/production-readiness.md) — honest per-area status
