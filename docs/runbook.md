# Operational Runbook

## Health endpoints
- `GET /api/v1/health/live` — process is up (no dependency checks).
- `GET /api/v1/health/ready` — checks DB connection and Redis connection;
  returns 503 with the failing dependency named if not ready.

## Incident: market-data provider outage (Yahoo/FRED unreachable)
1. Check `GET /api/v1/health/ready` and the admin provider-status panel
   (Phase D) or `provider_status` table for `circuit_state=OPEN`.
2. Confirm from provider status page / a manual `curl` whether the outage is
   external.
3. The circuit breaker should already be serving cached data with a stale-data
   banner — verify `data_quality_incidents` is recording `PROVIDER_FAILURE`
   rows rather than the app silently succeeding with bad data.
4. No manual action required for read paths; if writes/refreshes must be
   paused, set `MARKET_DATA_REFRESH_ENABLED=false` and restart the worker.
5. Once the provider recovers, the circuit breaker half-opens automatically;
   confirm a subsequent refresh job succeeds before re-enabling scheduled
   refreshes if they were paused.

## Incident: stale market data flagged in analytics
1. Identify affected instruments via `GET /instruments/{id}/price-quality` or
   the `data_quality_incidents` table filtered `incident_type=STALE`.
2. Trigger `POST /portfolios/{id}/refresh-prices` manually.
3. If still stale, check provider outage runbook above.
4. Do not clear the incident manually unless the underlying data is confirmed
   fresh — clearing without resolution hides a real gap from other users.

## Incident: failed database migration
1. `alembic current` to see the applied revision.
2. Inspect the failing migration's `upgrade()` for a partial-apply (Alembic
   wraps each migration in a transaction on Postgres, so a failure should
   auto-rollback; confirm via `alembic history` and table state).
3. Fix the migration script, do not hand-edit the `alembic_version` table
   unless you have confirmed the schema matches a specific revision exactly.
4. Re-run `alembic upgrade head` in staging before production.

## Incident: failed background job (Celery)
1. Check `celery -A app.workers.celery_app inspect active` / Flower (if
   deployed) for stuck tasks.
2. Failed tasks are retried with exponential backoff (see `workers/tasks.py`
   `retry_backoff=True`); persistent failures land in the dead-letter queue
   handling documented in that module's docstring.
3. Redis broker failure: workers will reconnect automatically; if Redis data
   was lost, in-flight (non-persisted) job state is lost but no financial
   data is at risk since jobs only refresh/derive data already durably stored
   in Postgres.

## Incident: corrupted CSV import
1. The import endpoint validates before writing (dtype/row-count/duplicate
   checks) and writes nothing on validation failure — check the returned
   error list first.
2. If a bad import was somehow committed, restore the affected portfolio to
   the prior `portfolio_version` via `POST /portfolios/{id}/versions/{version}/restore`
   (Phase D) or manually from the version's stored JSON in the interim.

## Rollback procedure
1. Application: redeploy the previous container image tag (CI publishes
   immutable tags per commit SHA).
2. Database: only roll back schema via a paired Alembic `downgrade` migration
   written for that release — never restore a full DB snapshot to undo an
   application-only bug, since that also discards legitimate user data
   created after the snapshot.
3. Always take a fresh backup (`pg_dump`) immediately before any rollback
   affecting the database.

## Backup & restore
- `pg_dump -Fc portfolio_platform > backup.dump` (see `docs/deployment.md`
  for the scheduled-backup configuration in production).
- Restore: `pg_restore --clean --if-exists -d portfolio_platform backup.dump`.
