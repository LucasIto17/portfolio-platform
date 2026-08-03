"""Instrument reference-data lookups. Wraps `InstrumentReferenceProvider` and
persists the result locally so subsequent lookups don't re-hit the provider,
and so instruments referenced by positions always have a stable local ID.
"""

from __future__ import annotations

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models.enums import AssetClass
from app.models.instrument import Currency, Instrument
from app.providers.base import InstrumentReferenceProvider
from app.providers.yahoo_finance import ProviderUnavailableError

_ASSET_CLASS_VALUES = {e.value for e in AssetClass}


def get_or_create_currency(db: Session, code: str) -> Currency:
    code = code.upper()
    currency = db.query(Currency).filter(Currency.code == code).one_or_none()
    if currency is not None:
        return currency
    currency = Currency(code=code, name=code, minor_unit_digits=2)
    db.add(currency)
    db.flush()
    return currency


def get_or_create_instrument(
    db: Session, provider: InstrumentReferenceProvider, symbol: str
) -> Instrument:
    symbol = symbol.upper().strip()
    existing = db.query(Instrument).filter(Instrument.symbol == symbol).one_or_none()
    if existing is not None:
        return existing

    try:
        metadata = provider.get_metadata(symbol)
    except ProviderUnavailableError as exc:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            f"Market data provider unavailable while looking up '{symbol}': {exc}",
        ) from exc

    if metadata is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"Unknown ticker: {symbol}")

    get_or_create_currency(db, metadata.currency)
    asset_class = metadata.asset_class if metadata.asset_class in _ASSET_CLASS_VALUES else "equity"

    instrument = Instrument(
        symbol=metadata.symbol.upper(),
        name=metadata.name,
        asset_class=AssetClass(asset_class),
        currency=metadata.currency.upper(),
        sector=metadata.sector,
        country=metadata.country,
        instrument_metadata={},
        is_active=True,
    )
    db.add(instrument)
    db.flush()
    return instrument


def search_instruments(
    db: Session, provider: InstrumentReferenceProvider, query: str, limit: int = 20
) -> list[Instrument]:
    query = query.strip()
    if not query:
        return []
    local_matches = (
        db.query(Instrument).filter(Instrument.symbol.ilike(f"{query}%")).limit(limit).all()
    )
    if local_matches:
        return local_matches

    try:
        results = provider.search(query, limit=limit)
    except ProviderUnavailableError:
        return []
    instruments = []
    for metadata in results:
        try:
            instruments.append(get_or_create_instrument(db, provider, metadata.symbol))
        except HTTPException:
            continue
    return instruments
