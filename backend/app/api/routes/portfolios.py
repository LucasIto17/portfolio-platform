import uuid

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.api.deps import (
    get_db,
    require_portfolio_archive,
    require_portfolio_read,
    require_portfolio_write,
)
from app.models.user import User
from app.schemas.portfolio import (
    PortfolioCreate,
    PortfolioListItem,
    PortfolioRead,
    PortfolioUpdate,
    PortfolioVersionRead,
)
from app.services import portfolio_service

router = APIRouter(prefix="/portfolios", tags=["portfolios"])


@router.get("", response_model=list[PortfolioListItem])
def list_portfolios(
    current_user: User = Depends(require_portfolio_read),
    db: Session = Depends(get_db),
) -> list[PortfolioListItem]:
    portfolios = portfolio_service.list_portfolios(db, current_user.organization_id)
    return [
        PortfolioListItem(
            id=p.id,
            name=p.name,
            base_currency=p.base_currency,
            status=p.status.value,
            position_count=len(p.positions),
            updated_at=p.updated_at,
        )
        for p in portfolios
    ]


@router.post("", response_model=PortfolioRead, status_code=status.HTTP_201_CREATED)
def create_portfolio(
    payload: PortfolioCreate,
    current_user: User = Depends(require_portfolio_write),
    db: Session = Depends(get_db),
) -> PortfolioRead:
    portfolio = portfolio_service.create_portfolio(
        db, current_user.organization_id, current_user.id, payload
    )
    db.commit()
    return _to_read(portfolio)


@router.get("/{portfolio_id}", response_model=PortfolioRead)
def get_portfolio(
    portfolio_id: uuid.UUID,
    current_user: User = Depends(require_portfolio_read),
    db: Session = Depends(get_db),
) -> PortfolioRead:
    portfolio = portfolio_service.get_portfolio_or_404(
        db, portfolio_id, current_user.organization_id
    )
    return _to_read(portfolio)


@router.patch("/{portfolio_id}", response_model=PortfolioRead)
def update_portfolio(
    portfolio_id: uuid.UUID,
    payload: PortfolioUpdate,
    current_user: User = Depends(require_portfolio_write),
    db: Session = Depends(get_db),
) -> PortfolioRead:
    portfolio = portfolio_service.get_portfolio_or_404(
        db, portfolio_id, current_user.organization_id
    )
    portfolio = portfolio_service.update_portfolio(db, portfolio, current_user.id, payload)
    db.commit()
    return _to_read(portfolio)


@router.post(
    "/{portfolio_id}/duplicate", response_model=PortfolioRead, status_code=status.HTTP_201_CREATED
)
def duplicate_portfolio(
    portfolio_id: uuid.UUID,
    new_name: str,
    current_user: User = Depends(require_portfolio_write),
    db: Session = Depends(get_db),
) -> PortfolioRead:
    portfolio = portfolio_service.get_portfolio_or_404(
        db, portfolio_id, current_user.organization_id
    )
    clone = portfolio_service.duplicate_portfolio(db, portfolio, current_user.id, new_name)
    db.commit()
    return _to_read(clone)


@router.post("/{portfolio_id}/archive", response_model=PortfolioRead)
def archive_portfolio(
    portfolio_id: uuid.UUID,
    current_user: User = Depends(require_portfolio_archive),
    db: Session = Depends(get_db),
) -> PortfolioRead:
    portfolio = portfolio_service.get_portfolio_or_404(
        db, portfolio_id, current_user.organization_id
    )
    portfolio = portfolio_service.archive_portfolio(db, portfolio, current_user.id)
    db.commit()
    return _to_read(portfolio)


@router.get("/{portfolio_id}/versions", response_model=list[PortfolioVersionRead])
def list_versions(
    portfolio_id: uuid.UUID,
    current_user: User = Depends(require_portfolio_read),
    db: Session = Depends(get_db),
) -> list[PortfolioVersionRead]:
    portfolio = portfolio_service.get_portfolio_or_404(
        db, portfolio_id, current_user.organization_id
    )
    return [
        PortfolioVersionRead(
            id=v.id,
            version_number=v.version_number,
            change_reason=v.change_reason,
            created_at=v.created_at,
        )
        for v in portfolio.versions
    ]


def _to_read(portfolio) -> PortfolioRead:
    return PortfolioRead(
        id=portfolio.id,
        organization_id=portfolio.organization_id,
        owner_user_id=portfolio.owner_user_id,
        name=portfolio.name,
        description=portfolio.description,
        base_currency=portfolio.base_currency,
        status=portfolio.status.value,
        benchmark_id=portfolio.benchmark_id,
        allow_short_positions=portfolio.allow_short_positions,
        created_at=portfolio.created_at,
        updated_at=portfolio.updated_at,
    )
