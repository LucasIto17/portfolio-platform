"""Provider-neutral interfaces. Business logic (services/, calc/) depends
only on these ABCs, never on a concrete vendor SDK — see
docs/data-providers.md for the licensed-vendor migration path.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import date

from app.providers.schemas import (
    FxObservationDTO,
    InstrumentMetadataDTO,
    MacroObservationDTO,
    MacroSeriesMetadataDTO,
    PriceObservationDTO,
)


class MarketDataProvider(ABC):
    name: str

    @abstractmethod
    def get_historical_prices(
        self, symbol: str, start: date, end: date
    ) -> list[PriceObservationDTO]:
        """Adjusted + unadjusted OHLCV observations between start and end (inclusive)."""

    @abstractmethod
    def get_dividends(self, symbol: str, start: date, end: date) -> list[PriceObservationDTO]: ...

    @abstractmethod
    def get_splits(self, symbol: str, start: date, end: date) -> list[PriceObservationDTO]: ...


class InstrumentReferenceProvider(ABC):
    name: str

    @abstractmethod
    def search(self, query: str, limit: int = 20) -> list[InstrumentMetadataDTO]: ...

    @abstractmethod
    def get_metadata(self, symbol: str) -> InstrumentMetadataDTO | None: ...


class FXDataProvider(ABC):
    name: str

    @abstractmethod
    def get_historical_rates(
        self, base_currency: str, quote_currency: str, start: date, end: date
    ) -> list[FxObservationDTO]: ...


class MacroDataProvider(ABC):
    name: str

    @abstractmethod
    def get_series_metadata(self, series_code: str) -> MacroSeriesMetadataDTO | None: ...

    @abstractmethod
    def get_series_observations(
        self, series_code: str, start: date, end: date
    ) -> list[MacroObservationDTO]: ...


class BenchmarkDataProvider(ABC):
    """Benchmarks/indices are priced the same way as any other instrument;
    this interface exists separately so a licensed vendor can route index
    levels through a dedicated feed if their contract requires it.
    """

    name: str

    @abstractmethod
    def get_historical_levels(
        self, symbol: str, start: date, end: date
    ) -> list[PriceObservationDTO]: ...
