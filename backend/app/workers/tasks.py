"""Background jobs. Idempotent by design: `refresh_prices` upserts on the
natural key (instrument, provider, field, observation_date), so re-running a
job after a partial failure or a duplicate scheduler trigger never creates
duplicate data — see docs/runbook.md "Incident: failed background job".
"""

from __future__ import annotations

from datetime import date, timedelta

from celery import shared_task
from celery.utils.log import get_task_logger

from app.core.config import get_settings
from app.db.session import SessionLocal
from app.models.instrument import Instrument
from app.models.portfolio import Portfolio, Position
from app.services import market_data_service

logger = get_task_logger(__name__)


@shared_task(
    name="app.workers.tasks.refresh_all_instrument_prices",
    bind=True,
    max_retries=3,
    retry_backoff=True,
    retry_backoff_max=300,
    retry_jitter=True,
)
def refresh_all_instrument_prices(self) -> dict:
    settings = get_settings()
    if not settings.market_data_refresh_enabled:
        logger.info("Market data refresh disabled via MARKET_DATA_REFRESH_ENABLED; skipping")
        return {"skipped": True}

    from app.providers.yahoo_finance import YahooFinanceProvider

    provider = YahooFinanceProvider()
    db = SessionLocal()
    refreshed, failed = 0, 0
    try:
        instrument_ids = (
            db.query(Position.instrument_id)
            .join(Portfolio, Portfolio.id == Position.portfolio_id)
            .filter(Portfolio.status == "active")
            .distinct()
            .all()
        )
        end = date.today()
        start = end - timedelta(days=7)
        for (instrument_id,) in instrument_ids:
            instrument = db.query(Instrument).filter(Instrument.id == instrument_id).one_or_none()
            if instrument is None:
                continue
            try:
                market_data_service.refresh_prices(
                    db, provider, instrument.id, instrument.symbol, start, end
                )
                db.commit()
                refreshed += 1
            except Exception as exc:  # noqa: BLE001 - one bad instrument must not abort the batch
                db.rollback()
                logger.warning("Failed to refresh prices for %s: %s", instrument.symbol, exc)
                failed += 1
        return {"refreshed": refreshed, "failed": failed}
    finally:
        db.close()
