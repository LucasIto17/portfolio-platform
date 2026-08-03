"""Price ingestion, upsert, and point-in-time retrieval.

Enforces two rules from docs/methodology.md: (1) no calculation may read a
price observed after the `as_of` date (no look-ahead), and (2) missing/stale
prices are surfaced via `quality_status`, never coerced to zero.
"""

from __future__ import annotations

import uuid
from datetime import UTC, date, datetime

import pandas as pd
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.enums import IncidentSeverity, IncidentType, PriceField, QualityStatus
from app.models.market_data import DataQualityIncident, PriceObservation, ProviderStatus
from app.providers.base import MarketDataProvider
from app.providers.validation import detect_extreme_returns

_FIELD_MAP = {f.value: f for f in PriceField}


def refresh_prices(
    db: Session,
    provider: MarketDataProvider,
    instrument_id: uuid.UUID,
    symbol: str,
    start: date,
    end: date,
) -> int:
    """Fetches, validates, and upserts price observations. Returns the number
    of observation rows written. Raises `ProviderUnavailableError` if the
    provider cannot be reached — callers must fall back to existing cached
    data rather than treat this as a fatal error for the whole request.
    """
    _update_provider_status_before_call(db, provider.name)
    try:
        observations = provider.get_historical_prices(symbol, start, end)
    except Exception as exc:
        _record_provider_failure(db, provider.name, str(exc))
        _log_incident(
            db,
            instrument_id,
            IncidentType.PROVIDER_FAILURE,
            IncidentSeverity.WARNING,
            {"provider": provider.name, "error": str(exc)},
        )
        raise

    _record_provider_success(db, provider.name)

    written = 0
    for obs in observations:
        if obs.field not in _FIELD_MAP:
            continue
        existing = (
            db.query(PriceObservation)
            .filter(
                PriceObservation.instrument_id == instrument_id,
                PriceObservation.provider == obs.provider,
                PriceObservation.field == _FIELD_MAP[obs.field],
                PriceObservation.observation_date == obs.observation_date,
            )
            .one_or_none()
        )
        if existing is not None:
            existing.value = obs.value
            existing.retrieved_at = obs.retrieved_at
            existing.quality_status = QualityStatus.VALID
        else:
            db.add(
                PriceObservation(
                    instrument_id=instrument_id,
                    provider=obs.provider,
                    field=_FIELD_MAP[obs.field],
                    value=obs.value,
                    currency=obs.currency,
                    observation_date=obs.observation_date,
                    retrieved_at=obs.retrieved_at,
                    timezone=obs.timezone,
                    is_adjusted=obs.is_adjusted,
                    source_frequency=obs.source_frequency,
                    quality_status=QualityStatus.VALID,
                )
            )
        written += 1
    db.flush()

    _detect_and_log_extreme_returns(db, instrument_id)
    return written


def get_price_series(
    db: Session,
    instrument_id: uuid.UUID,
    start: date,
    end: date,
    field: PriceField = PriceField.ADJ_CLOSE,
) -> pd.Series:
    """Point-in-time series: only observations with `observation_date <= end`
    are ever returned, and only dates >= start. Index is sorted ascending
    (enforced) so `calc/returns.py` validation never rejects it.
    """
    rows = (
        db.query(PriceObservation.observation_date, PriceObservation.value)
        .filter(
            PriceObservation.instrument_id == instrument_id,
            PriceObservation.field == field,
            PriceObservation.observation_date >= start,
            PriceObservation.observation_date <= end,
        )
        .order_by(PriceObservation.observation_date.asc())
        .all()
    )
    if not rows:
        return pd.Series(dtype=float)
    dates = pd.DatetimeIndex([r[0] for r in rows])
    values = [float(r[1]) for r in rows]
    series = pd.Series(values, index=dates)
    return series[~series.index.duplicated(keep="last")].sort_index()


def get_latest_price_with_quality(
    db: Session, instrument_id: uuid.UUID, as_of: date, field: PriceField = PriceField.CLOSE
) -> tuple[float | None, str | None, date | None, str]:
    """Returns (value, currency, observation_date, quality_status). Never
    returns a price observed after `as_of` (no look-ahead), and never
    fabricates a value when none is available.
    """
    settings = get_settings()
    row = (
        db.query(PriceObservation)
        .filter(
            PriceObservation.instrument_id == instrument_id,
            PriceObservation.field == field,
            PriceObservation.observation_date <= as_of,
        )
        .order_by(PriceObservation.observation_date.desc())
        .first()
    )
    if row is None:
        return None, None, None, QualityStatus.FAILED.value

    gap_days = (as_of - row.observation_date).days
    if gap_days <= 1:
        quality = QualityStatus.VALID
    elif gap_days <= settings.stale_gap_forward_fill_days:
        quality = QualityStatus.WARNING
    else:
        quality = QualityStatus.STALE
    return float(row.value), row.currency, row.observation_date, quality.value


def _detect_and_log_extreme_returns(db: Session, instrument_id: uuid.UUID) -> None:
    rows = (
        db.query(PriceObservation.observation_date, PriceObservation.value)
        .filter(
            PriceObservation.instrument_id == instrument_id,
            PriceObservation.field == PriceField.CLOSE,
        )
        .order_by(PriceObservation.observation_date.asc())
        .all()
    )
    if len(rows) < 2:
        return
    close = pd.Series([float(r[1]) for r in rows], index=pd.DatetimeIndex([r[0] for r in rows]))
    extreme = detect_extreme_returns(close)
    for obs_date, ret in extreme.items():
        _log_incident(
            db,
            instrument_id,
            IncidentType.EXTREME_RETURN,
            IncidentSeverity.WARNING,
            {"observation_date": str(obs_date.date()), "return": ret},
        )


def _log_incident(
    db: Session,
    instrument_id: uuid.UUID | None,
    incident_type: IncidentType,
    severity: IncidentSeverity,
    details: dict,
) -> None:
    db.add(
        DataQualityIncident(
            instrument_id=instrument_id,
            incident_type=incident_type,
            severity=severity,
            details=details,
            detected_at=datetime.now(UTC),
        )
    )
    db.flush()


def _update_provider_status_before_call(db: Session, provider_name: str) -> ProviderStatus:
    status_row = (
        db.query(ProviderStatus).filter(ProviderStatus.provider == provider_name).one_or_none()
    )
    if status_row is None:
        status_row = ProviderStatus(provider=provider_name)
        db.add(status_row)
        db.flush()
    return status_row


def _record_provider_success(db: Session, provider_name: str) -> None:
    status_row = _update_provider_status_before_call(db, provider_name)
    status_row.circuit_state = "closed"
    status_row.consecutive_failures = 0
    status_row.last_success_at = datetime.now(UTC)
    db.flush()


def _record_provider_failure(db: Session, provider_name: str, error: str) -> None:
    status_row = _update_provider_status_before_call(db, provider_name)
    status_row.consecutive_failures += 1
    status_row.last_failure_at = datetime.now(UTC)
    status_row.last_error = error[:1000]
    if status_row.consecutive_failures >= get_settings().circuit_breaker_fail_threshold:
        status_row.circuit_state = "open"
    db.flush()
