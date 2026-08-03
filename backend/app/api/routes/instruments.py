from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_db, require_portfolio_read
from app.api.provider_deps import get_market_data_provider
from app.models.user import User
from app.providers.yahoo_finance import YahooFinanceProvider
from app.schemas.instrument import InstrumentRead, InstrumentSearchResult
from app.services import instrument_service

router = APIRouter(prefix="/instruments", tags=["instruments"])


@router.get("/search", response_model=InstrumentSearchResult)
def search_instruments(
    q: str = Query(min_length=1, max_length=32),
    _current_user: User = Depends(require_portfolio_read),
    db: Session = Depends(get_db),
    provider: YahooFinanceProvider = Depends(get_market_data_provider),
) -> InstrumentSearchResult:
    instruments = instrument_service.search_instruments(db, provider, q)
    db.commit()
    return InstrumentSearchResult(
        query=q,
        results=[
            InstrumentRead(
                id=i.id,
                symbol=i.symbol,
                name=i.name,
                asset_class=i.asset_class.value,
                currency=i.currency,
                sector=i.sector,
                country=i.country,
                is_active=i.is_active,
            )
            for i in instruments
        ],
    )
