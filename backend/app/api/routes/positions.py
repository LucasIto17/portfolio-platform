import uuid

from fastapi import APIRouter, Depends, HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from app.api.deps import get_db, require_portfolio_read, require_position_write
from app.api.provider_deps import get_market_data_provider
from app.models.portfolio import Position
from app.models.user import User
from app.providers.yahoo_finance import YahooFinanceProvider
from app.schemas.position import CsvImportResult, PositionCreate, PositionRead, PositionUpdate
from app.services import portfolio_service, position_service

router = APIRouter(tags=["positions"])


def _to_read(position: Position) -> PositionRead:
    return PositionRead(
        id=position.id,
        portfolio_id=position.portfolio_id,
        instrument_id=position.instrument_id,
        symbol=position.instrument.symbol,
        quantity=position.quantity,
        purchase_price=position.purchase_price,
        target_weight=position.target_weight,
        currency=position.currency,
        opened_at=position.opened_at,
    )


@router.get("/portfolios/{portfolio_id}/positions", response_model=list[PositionRead])
def list_positions(
    portfolio_id: uuid.UUID,
    current_user: User = Depends(require_portfolio_read),
    db: Session = Depends(get_db),
) -> list[PositionRead]:
    portfolio = portfolio_service.get_portfolio_or_404(
        db, portfolio_id, current_user.organization_id
    )
    return [_to_read(p) for p in portfolio.positions]


@router.post(
    "/portfolios/{portfolio_id}/positions",
    response_model=PositionRead,
    status_code=status.HTTP_201_CREATED,
)
def add_position(
    portfolio_id: uuid.UUID,
    payload: PositionCreate,
    current_user: User = Depends(require_position_write),
    db: Session = Depends(get_db),
    provider: YahooFinanceProvider = Depends(get_market_data_provider),
) -> PositionRead:
    portfolio = portfolio_service.get_portfolio_or_404(
        db, portfolio_id, current_user.organization_id
    )
    position = position_service.add_position(db, portfolio, current_user.id, provider, payload)
    db.commit()
    return _to_read(position)


@router.post(
    "/portfolios/{portfolio_id}/positions/import-csv",
    response_model=CsvImportResult,
    status_code=status.HTTP_201_CREATED,
)
async def import_positions_csv(
    portfolio_id: uuid.UUID,
    file: UploadFile,
    current_user: User = Depends(require_position_write),
    db: Session = Depends(get_db),
    provider: YahooFinanceProvider = Depends(get_market_data_provider),
) -> CsvImportResult:
    portfolio = portfolio_service.get_portfolio_or_404(
        db, portfolio_id, current_user.organization_id
    )
    content = await file.read()
    result = position_service.import_positions_csv(
        db, portfolio, current_user.id, provider, content
    )
    db.commit()
    return result


def _get_position_or_404(
    db: Session, position_id: uuid.UUID, organization_id: uuid.UUID
) -> Position:
    position = (
        db.query(Position)
        .join(Position.portfolio)
        .filter(Position.id == position_id, Position.portfolio.has(organization_id=organization_id))
        .one_or_none()
    )
    if position is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Position not found")
    return position


@router.patch("/positions/{position_id}", response_model=PositionRead)
def update_position(
    position_id: uuid.UUID,
    payload: PositionUpdate,
    current_user: User = Depends(require_position_write),
    db: Session = Depends(get_db),
) -> PositionRead:
    position = _get_position_or_404(db, position_id, current_user.organization_id)
    position = position_service.update_position(db, position, current_user.id, payload)
    db.commit()
    return _to_read(position)


@router.delete("/positions/{position_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_position(
    position_id: uuid.UUID,
    current_user: User = Depends(require_position_write),
    db: Session = Depends(get_db),
) -> None:
    position = _get_position_or_404(db, position_id, current_user.organization_id)
    position_service.delete_position(db, position, current_user.id)
    db.commit()
