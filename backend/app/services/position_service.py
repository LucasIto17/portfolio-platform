"""Position add/update/delete and CSV import.

Sizing precedence when a position is created: explicit `quantity` wins; else
`market_value` is converted to a quantity using the latest available price;
else `target_weight` is stored as-is with `quantity=0` — converting a target
weight into an actual share count requires knowing portfolio NAV, which is
the rebalancing engine's job (Phase D, scaffolded) rather than something this
endpoint should approximate silently.
"""

from __future__ import annotations

import contextlib
import io
import uuid
from datetime import UTC, date, datetime
from decimal import Decimal

import pandas as pd
from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models.enums import PriceField
from app.models.instrument import Instrument
from app.models.portfolio import Portfolio, Position
from app.providers.base import InstrumentReferenceProvider, MarketDataProvider
from app.schemas.position import CsvImportResult, CsvImportRowError, PositionCreate, PositionUpdate
from app.services import instrument_service, market_data_service
from app.services.audit_service import record_audit_event

MAX_CSV_ROWS = 5000
MAX_CSV_BYTES = 2 * 1024 * 1024
REQUIRED_CSV_COLUMNS = {"symbol", "currency"}


def _resolve_quantity(
    db: Session,
    provider: MarketDataProvider,
    instrument: Instrument,
    payload: PositionCreate,
) -> Decimal:
    if payload.quantity is not None:
        return payload.quantity

    today = date.today()
    # Best-effort refresh; fall through to whatever is already cached if the
    # provider is unavailable.
    with contextlib.suppress(Exception):
        market_data_service.refresh_prices(
            db,
            provider,
            instrument.id,
            instrument.symbol,
            today.replace(year=today.year - 1),
            today,
        )

    price, _currency, _obs_date, quality = market_data_service.get_latest_price_with_quality(
        db, instrument.id, today, field=PriceField.CLOSE
    )
    if payload.market_value is not None:
        if price is None:
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_ENTITY,
                f"Cannot resolve quantity from market_value for {instrument.symbol}: "
                "no price available",
            )
        return (payload.market_value / Decimal(str(price))).quantize(Decimal("0.000001"))

    # target_weight only: quantity left at 0, materialised later by rebalancing (Phase D).
    return Decimal("0")


def add_position(
    db: Session,
    portfolio: Portfolio,
    user_id: uuid.UUID,
    provider: InstrumentReferenceProvider,
    payload: PositionCreate,
) -> Position:
    instrument = instrument_service.get_or_create_instrument(db, provider, payload.symbol)

    existing = (
        db.query(Position)
        .filter(Position.portfolio_id == portfolio.id, Position.instrument_id == instrument.id)
        .one_or_none()
    )
    if existing is not None:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"Position in {instrument.symbol} already exists on this portfolio",
        )

    if (
        payload.quantity is not None
        and payload.quantity < 0
        and not portfolio.allow_short_positions
    ):
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            "This portfolio does not permit short positions",
        )

    quantity = _resolve_quantity(db, provider, instrument, payload)

    position = Position(
        portfolio_id=portfolio.id,
        instrument_id=instrument.id,
        quantity=quantity,
        purchase_price=payload.purchase_price,
        target_weight=payload.target_weight,
        currency=payload.currency.upper(),
        opened_at=datetime.combine(payload.opened_at, datetime.min.time(), tzinfo=UTC)
        if payload.opened_at
        else datetime.now(UTC),
    )
    db.add(position)
    db.flush()
    record_audit_event(
        db,
        organization_id=portfolio.organization_id,
        user_id=user_id,
        action="position.create",
        entity_type="position",
        entity_id=position.id,
        after={"symbol": instrument.symbol, "quantity": str(quantity)},
    )
    return position


def update_position(
    db: Session, position: Position, user_id: uuid.UUID, payload: PositionUpdate
) -> Position:
    before = {"quantity": str(position.quantity)}
    if payload.quantity is not None:
        position.quantity = payload.quantity
    if payload.purchase_price is not None:
        position.purchase_price = payload.purchase_price
    if payload.target_weight is not None:
        position.target_weight = payload.target_weight
    db.flush()
    record_audit_event(
        db,
        organization_id=position.portfolio.organization_id,
        user_id=user_id,
        action="position.update",
        entity_type="position",
        entity_id=position.id,
        before=before,
        after={"quantity": str(position.quantity)},
    )
    return position


def delete_position(db: Session, position: Position, user_id: uuid.UUID) -> None:
    record_audit_event(
        db,
        organization_id=position.portfolio.organization_id,
        user_id=user_id,
        action="position.delete",
        entity_type="position",
        entity_id=position.id,
        before={"instrument_id": str(position.instrument_id), "quantity": str(position.quantity)},
    )
    db.delete(position)
    db.flush()


def parse_positions_csv(content: bytes) -> tuple[list[PositionCreate], list[CsvImportRowError]]:
    if len(content) > MAX_CSV_BYTES:
        raise HTTPException(
            status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, "CSV file exceeds the 2MB limit"
        )

    try:
        df = pd.read_csv(
            io.BytesIO(content), dtype=str, keep_default_na=False, nrows=MAX_CSV_ROWS + 1
        )
    except Exception as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, f"Could not parse CSV: {exc}") from exc

    if len(df) > MAX_CSV_ROWS:
        raise HTTPException(
            status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, f"CSV exceeds {MAX_CSV_ROWS} rows"
        )

    missing_columns = REQUIRED_CSV_COLUMNS - set(c.lower() for c in df.columns)
    if missing_columns:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST, f"CSV missing required columns: {missing_columns}"
        )

    df.columns = [c.lower().strip() for c in df.columns]

    parsed: list[PositionCreate] = []
    errors: list[CsvImportRowError] = []
    for idx, row in df.iterrows():
        row_number = idx + 2  # account for header row and 1-indexing
        try:
            parsed.append(
                PositionCreate(
                    symbol=row["symbol"],
                    quantity=Decimal(row["quantity"]) if row.get("quantity") else None,
                    market_value=Decimal(row["market_value"]) if row.get("market_value") else None,
                    target_weight=Decimal(row["target_weight"])
                    if row.get("target_weight")
                    else None,
                    purchase_price=Decimal(row["purchase_price"])
                    if row.get("purchase_price")
                    else None,
                    currency=row["currency"],
                    opened_at=date.fromisoformat(row["opened_at"])
                    if row.get("opened_at")
                    else None,
                )
            )
        except Exception as exc:  # noqa: BLE001 - row-level validation errors are collected, not raised
            errors.append(CsvImportRowError(row_number=row_number, message=str(exc)))
    return parsed, errors


def import_positions_csv(
    db: Session,
    portfolio: Portfolio,
    user_id: uuid.UUID,
    provider: InstrumentReferenceProvider,
    content: bytes,
) -> CsvImportResult:
    rows, parse_errors = parse_positions_csv(content)
    imported = 0
    errors = list(parse_errors)
    for i, row in enumerate(rows):
        try:
            add_position(db, portfolio, user_id, provider, row)
            imported += 1
        except HTTPException as exc:
            errors.append(CsvImportRowError(row_number=i + 2, message=str(exc.detail)))
    return CsvImportResult(imported_count=imported, skipped_count=len(errors), errors=errors)
