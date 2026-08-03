# Security Model

## Authentication
- Email + bcrypt-hashed password (cost factor 12) for local accounts.
- JWT access token (15 min) + refresh token (7 days, rotated on use, stored
  hashed in DB so a leaked DB dump doesn't yield usable refresh tokens).
- Design is OIDC-compatible: the `User` model and auth dependency are shaped
  so an external OIDC provider can populate the same `User`/`Organization`
  records in Phase D without a schema change (`external_subject_id` column
  reserved, nullable).

## Authorisation
- RBAC roles: `administrator`, `portfolio_manager`, `analyst`, `risk_reviewer`,
  `read_only`. Permissions are a JSONB map on `Role`, checked via a FastAPI
  dependency (`require_permission("portfolio:write")`) on every mutating route.
- Organisation isolation: every repository query filters by
  `organization_id == current_user.organization_id` at the query-construction
  layer (`app/services/base_repository.py`), not left to individual endpoints,
  so a forgotten filter can't leak cross-tenant data.

## Transport & headers
- HTTPS terminated at Nginx/managed load balancer in production
  (`docs/deployment.md`).
- Security headers middleware: `Strict-Transport-Security`,
  `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`,
  `Content-Security-Policy` (restrictive default), `Referrer-Policy`.
- CORS: explicit allow-list from `CORS_ALLOWED_ORIGINS` env var, never `*`
  in production.

## Input handling
- All request/response bodies validated through Pydantic v2 schemas with
  explicit types, bounds (e.g. `quantity: Decimal = Field(ge=0)` unless short
  positions are explicitly permitted on that portfolio), and `extra="forbid"`
  to reject unexpected fields.
- SQL access exclusively through SQLAlchemy ORM/Core parameterised queries —
  no raw string interpolation into SQL.
- File imports (CSV) parsed with `pandas.read_csv` under a strict dtype/size
  cap (max rows, max file size) and never `eval`/`pickle`-based deserialization.

## Rate limiting & abuse controls
- Redis token-bucket rate limiting on `/auth/*` (protect against credential
  stuffing) and on provider-refresh endpoints (protect the free Yahoo/FRED
  quota and the app's own circuit breaker).

## Secrets
- No secrets in source control; `.env` is gitignored, `.env.example` documents
  every variable name with a placeholder, never a real value.
- Production secrets injected via the hosting platform's secret manager
  (documented per-provider in `docs/deployment.md`), not baked into images.

## Audit logging
- `audit_events` row written for: portfolio create/edit/archive/duplicate,
  position add/edit/delete, analytics run, optimisation run, report export,
  role/permission change, manual data override. Each row stores actor,
  organisation, action, before/after JSON, reason (required for overrides),
  and timestamp. Passwords, tokens, and secrets are never written to logs or
  audit rows — enforced by a shared `redact()` helper used by the logging
  middleware.

## Dependency & vulnerability scanning
- CI runs `pip-audit` (Python) and `npm audit --production` (frontend) plus
  `ruff`/`bandit` static analysis on every PR; a failing high-severity finding
  blocks merge.

## Container hardening
- Backend/worker containers run as a non-root `app` user, read-only root
  filesystem where the app allows it, and drop unnecessary Linux capabilities
  in the production Compose file.

## What this is *not*
Implementing the above controls does not constitute regulatory compliance
(e.g. SOC 2, GDPR, SEC/FINRA books-and-records rules). Organisations deploying
this platform for real client assets must perform their own compliance review;
this repository provides security **hygiene**, not a compliance attestation.
