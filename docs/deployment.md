# Deployment Guide

## Local development

```bash
cp .env.example .env
# Generate a real secret: python -c "import secrets; print(secrets.token_urlsafe(48))"
docker compose up --build
docker compose exec backend alembic upgrade head
docker compose exec backend python scripts/seed.py
```

- Backend: http://localhost:8000 (docs at `/docs`)
- Frontend: http://localhost:5173
- Postgres: localhost:5432, Redis: localhost:6379

Demo login (created by the seed script): `demo@acme-demo-capital.com` /
`demo-password-change-me`.

## Running the backend without Docker (lightweight local dev)

```bash
cd backend
python -m venv .venv && source .venv/bin/activate  # or .venv\Scripts\activate on Windows
pip install -e ".[dev]"
export DATABASE_URL="sqlite:///./dev.db"   # SQLite is fine for lightweight local dev only
export JWT_SECRET_KEY="dev-only-secret"
alembic upgrade head
python scripts/seed.py
uvicorn app.main:app --reload
```

## Running the frontend without Docker

```bash
cd frontend
npm install
npm run dev
```

## Production deployment (single mainstream cloud provider — reference: a VM/VPS with Docker)

This repository documents a straightforward path: any host that can run
`docker compose` (a DigitalOcean/Linode/Hetzner VM, an AWS EC2 instance, etc.).

1. Provision a VM (2 vCPU / 4GB RAM is a reasonable starting point) and install
   Docker + Docker Compose.
2. Copy the repository (or just `docker-compose.prod.yml`, `nginx/`, and
   `.env`) to the host. **Never commit the real `.env`.**
3. Populate `.env` with production values — a strong `JWT_SECRET_KEY`, real
   database credentials, `CORS_ALLOWED_ORIGINS` set to your real domain, and
   (optionally) `FRED_API_KEY`.
4. Build and push images (or build directly on the host for a single-VM setup):
   ```bash
   docker build -t portfolio-platform-backend:latest ./backend
   docker build -t portfolio-platform-frontend:latest ./frontend
   ```
5. Start the stack:
   ```bash
   docker compose -f docker-compose.prod.yml up -d
   docker compose -f docker-compose.prod.yml exec backend alembic upgrade head
   ```
6. Point DNS at the host and obtain a TLS certificate (e.g. certbot) for
   `nginx/certs/`; uncomment the HTTPS `server` block in `nginx/nginx.conf`.
7. Verify `GET /api/v1/health/ready` returns 200 before considering the
   deployment live.

### Render Blueprint (fastest path to a live URL)

A [`render.yaml`](../render.yaml) blueprint is included at the repo root. In
the Render dashboard: **New → Blueprint → select this repo**. It provisions a
free Postgres instance, the FastAPI backend, a Celery worker, and the static
frontend automatically. Free-tier caveats (Render's free Postgres expires
after 90 days; free web services sleep after 15 minutes idle) are noted
inline in the file. Render has no free managed Redis, so `REDIS_URL` /
`CELERY_BROKER_URL` / `CELERY_RESULT_BACKEND` are left as manually-set
secrets — the simplest free option is a small [Upstash](https://upstash.com)
Redis database (their free tier is sized for exactly this kind of demo).
After the blueprint deploys, run the one-off commands from a Render shell:

```bash
alembic upgrade head
python scripts/seed.py
```

### Managed alternatives (documented, not built here)

- **Container platform** (AWS ECS/Fargate, DigitalOcean App Platform, Fly.io):
  push the same two images; use the platform's managed Postgres/Redis instead
  of the `db`/`redis` services in `docker-compose.prod.yml`; inject env vars
  via the platform's secret manager.
- **Database**: prefer a managed Postgres (RDS, DO Managed Databases, Neon)
  over the containerized `db` service for anything beyond a single-VM demo —
  gives you automated backups and point-in-time recovery for free.

## Zero/low-downtime migration considerations

- Alembic migrations run as a separate step (`alembic upgrade head`), not on
  container start, so a failed migration never leaves a partially-started API
  process serving traffic against a half-migrated schema.
- Additive migrations (new nullable columns, new tables) are safe to run
  before deploying new application code. Destructive migrations (column
  drops/renames) should be split into an "add" release, a "backfill+switch"
  release, and a "drop" release — not built as tooling here, but the pattern
  to follow given Alembic's linear revision model.

## Secrets management

- Local/dev: `.env` file (gitignored).
- Production: platform secret manager (AWS Secrets Manager / SSM Parameter
  Store, DigitalOcean App Platform env vars marked "encrypted", Fly.io
  secrets, etc.) injected as environment variables into the container — never
  baked into the image, never committed.

## Backup & restore

See `docs/runbook.md` "Backup & restore" for the `pg_dump`/`pg_restore`
commands. In production, schedule `pg_dump` via a cron job or your managed
database provider's automated backup feature; store dumps somewhere durable
and access-controlled (e.g. a private object storage bucket), not on the
same VM as the database.

## Staging vs. production

Run an identical `docker-compose.prod.yml` stack against a separate database
and a `staging.` subdomain before promoting an image tag to production. CI
publishes images tagged with the commit SHA so the same artifact can be
promoted verbatim rather than rebuilt.
