"""Portfolio CRUD, versioning, duplication, archival.

Organisation isolation is enforced here, not left to route handlers: every
lookup filters by `organization_id`, so a user can never fetch (or overwrite)
another organisation's portfolio even if they guess a valid UUID.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models.enums import PortfolioStatus
from app.models.portfolio import Portfolio, PortfolioVersion, Position
from app.schemas.portfolio import PortfolioCreate, PortfolioUpdate
from app.services import instrument_service
from app.services.audit_service import record_audit_event


def get_portfolio_or_404(
    db: Session, portfolio_id: uuid.UUID, organization_id: uuid.UUID
) -> Portfolio:
    portfolio = (
        db.query(Portfolio)
        .filter(Portfolio.id == portfolio_id, Portfolio.organization_id == organization_id)
        .one_or_none()
    )
    if portfolio is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Portfolio not found")
    return portfolio


def list_portfolios(db: Session, organization_id: uuid.UUID) -> list[Portfolio]:
    return (
        db.query(Portfolio)
        .filter(Portfolio.organization_id == organization_id)
        .order_by(Portfolio.updated_at.desc())
        .all()
    )


def create_portfolio(
    db: Session, organization_id: uuid.UUID, owner_user_id: uuid.UUID, payload: PortfolioCreate
) -> Portfolio:
    instrument_service.get_or_create_currency(db, payload.base_currency)
    portfolio = Portfolio(
        organization_id=organization_id,
        owner_user_id=owner_user_id,
        name=payload.name,
        description=payload.description,
        base_currency=payload.base_currency.upper(),
        benchmark_id=payload.benchmark_id,
        allow_short_positions=payload.allow_short_positions,
        status=PortfolioStatus.ACTIVE,
    )
    db.add(portfolio)
    db.flush()
    _create_version_snapshot(db, portfolio, owner_user_id, "Initial creation")
    record_audit_event(
        db,
        organization_id=organization_id,
        user_id=owner_user_id,
        action="portfolio.create",
        entity_type="portfolio",
        entity_id=portfolio.id,
        after={"name": portfolio.name, "base_currency": portfolio.base_currency},
    )
    return portfolio


def update_portfolio(
    db: Session,
    portfolio: Portfolio,
    user_id: uuid.UUID,
    payload: PortfolioUpdate,
    reason: str | None = None,
) -> Portfolio:
    before = {"name": portfolio.name, "benchmark_id": str(portfolio.benchmark_id)}
    if payload.name is not None:
        portfolio.name = payload.name
    if payload.description is not None:
        portfolio.description = payload.description
    if payload.benchmark_id is not None:
        portfolio.benchmark_id = payload.benchmark_id
    if payload.allow_short_positions is not None:
        portfolio.allow_short_positions = payload.allow_short_positions
    db.flush()
    _create_version_snapshot(db, portfolio, user_id, reason or "Portfolio updated")
    record_audit_event(
        db,
        organization_id=portfolio.organization_id,
        user_id=user_id,
        action="portfolio.update",
        entity_type="portfolio",
        entity_id=portfolio.id,
        before=before,
        after={"name": portfolio.name, "benchmark_id": str(portfolio.benchmark_id)},
        reason=reason,
    )
    return portfolio


def duplicate_portfolio(
    db: Session, portfolio: Portfolio, user_id: uuid.UUID, new_name: str
) -> Portfolio:
    clone = Portfolio(
        organization_id=portfolio.organization_id,
        owner_user_id=user_id,
        name=new_name,
        description=portfolio.description,
        base_currency=portfolio.base_currency,
        benchmark_id=portfolio.benchmark_id,
        allow_short_positions=portfolio.allow_short_positions,
        status=PortfolioStatus.ACTIVE,
    )
    db.add(clone)
    db.flush()
    for position in portfolio.positions:
        db.add(
            Position(
                portfolio_id=clone.id,
                instrument_id=position.instrument_id,
                quantity=position.quantity,
                purchase_price=position.purchase_price,
                target_weight=position.target_weight,
                currency=position.currency,
                opened_at=position.opened_at,
            )
        )
    db.flush()
    _create_version_snapshot(db, clone, user_id, f"Duplicated from portfolio {portfolio.id}")
    record_audit_event(
        db,
        organization_id=portfolio.organization_id,
        user_id=user_id,
        action="portfolio.duplicate",
        entity_type="portfolio",
        entity_id=clone.id,
        before={"source_portfolio_id": str(portfolio.id)},
    )
    return clone


def archive_portfolio(db: Session, portfolio: Portfolio, user_id: uuid.UUID) -> Portfolio:
    portfolio.status = PortfolioStatus.ARCHIVED
    portfolio.archived_at = datetime.now(UTC)
    db.flush()
    record_audit_event(
        db,
        organization_id=portfolio.organization_id,
        user_id=user_id,
        action="portfolio.archive",
        entity_type="portfolio",
        entity_id=portfolio.id,
    )
    return portfolio


def _create_version_snapshot(
    db: Session, portfolio: Portfolio, user_id: uuid.UUID, reason: str
) -> PortfolioVersion:
    latest = (
        db.query(PortfolioVersion)
        .filter(PortfolioVersion.portfolio_id == portfolio.id)
        .order_by(PortfolioVersion.version_number.desc())
        .first()
    )
    next_version = (latest.version_number + 1) if latest else 1
    positions_snapshot = [
        {
            "instrument_id": str(p.instrument_id),
            "quantity": str(p.quantity),
            "purchase_price": str(p.purchase_price) if p.purchase_price is not None else None,
            "target_weight": str(p.target_weight) if p.target_weight is not None else None,
            "currency": p.currency,
        }
        for p in portfolio.positions
    ]
    version = PortfolioVersion(
        portfolio_id=portfolio.id,
        version_number=next_version,
        snapshot_of_positions={"positions": positions_snapshot},
        change_reason=reason,
        created_by=user_id,
    )
    db.add(version)
    db.flush()
    return version
