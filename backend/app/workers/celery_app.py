from celery import Celery

from app.core.config import get_settings

settings = get_settings()

celery_app = Celery(
    "portfolio_platform",
    broker=settings.celery_broker_url,
    backend=settings.celery_result_backend,
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    beat_schedule={
        "refresh-prices-daily": {
            "task": "app.workers.tasks.refresh_all_instrument_prices",
            "schedule": 24 * 60 * 60.0,
        },
    },
)

celery_app.autodiscover_tasks(["app.workers"])
