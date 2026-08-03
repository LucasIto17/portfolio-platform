"""Yahoo Finance adapter (development / non-critical use only).

Implements `MarketDataProvider`, `InstrumentReferenceProvider`,
`BenchmarkDataProvider`, and `FXDataProvider` on top of `yfinance`. See
docs/data-providers.md for the resilience controls implemented here and the
explicit disclosure that this is NOT institutional-grade real-time data.
"""

from __future__ import annotations

import time
from datetime import UTC, date, datetime
from typing import Any

from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential_jitter

from app.core.cache import CacheBackend, InMemoryTTLCache
from app.core.rate_limiter import TokenBucket
from app.providers.base import (
    BenchmarkDataProvider,
    FXDataProvider,
    InstrumentReferenceProvider,
    MarketDataProvider,
)
from app.providers.circuit_breaker import CircuitBreaker
from app.providers.schemas import FxObservationDTO, InstrumentMetadataDTO, PriceObservationDTO
from app.providers.validation import validate_ohlcv_frame

PROVIDER_NAME = "yahoo_finance"


class ProviderUnavailableError(RuntimeError):
    """Raised when the circuit is open or all retries are exhausted. Callers
    must catch this and fall back to cached data + a visible status banner —
    never invent a value.
    """


class YahooFinanceProvider(
    MarketDataProvider, InstrumentReferenceProvider, BenchmarkDataProvider, FXDataProvider
):
    name = PROVIDER_NAME

    def __init__(
        self,
        yf_module: Any | None = None,
        cache: CacheBackend | None = None,
        price_cache_ttl_seconds: int = 900,
        metadata_cache_ttl_seconds: int = 86_400,
        circuit_breaker: CircuitBreaker | None = None,
        rate_limiter: TokenBucket | None = None,
    ) -> None:
        if yf_module is None:
            # Imported lazily so unit tests never require network access.
            import yfinance as yf_module
        self._yf = yf_module
        self._cache = cache or InMemoryTTLCache()
        self._price_ttl = price_cache_ttl_seconds
        self._metadata_ttl = metadata_cache_ttl_seconds
        self._breaker = circuit_breaker or CircuitBreaker()
        self._rate_limiter = rate_limiter or TokenBucket(capacity=10, refill_per_second=2.0)

    def _throttle(self) -> None:
        waited = 0.0
        while not self._rate_limiter.try_consume() and waited < 5.0:
            time.sleep(0.05)
            waited += 0.05

    @retry(
        stop=stop_after_attempt(4),
        wait=wait_exponential_jitter(initial=0.5, max=8),
        retry=retry_if_exception_type(Exception),
        reraise=True,
    )
    def _download(self, symbol: str, start: date, end: date) -> Any:
        if not self._breaker.allow_request():
            raise ProviderUnavailableError(f"Circuit open for provider {self.name}")
        self._throttle()
        try:
            ticker = self._yf.Ticker(symbol)
            df = ticker.history(start=start.isoformat(), end=end.isoformat(), auto_adjust=False)
        except Exception:
            self._breaker.record_failure()
            raise
        if df is None or df.empty:
            self._breaker.record_failure()
            raise ProviderUnavailableError(f"No data returned for {symbol}")
        self._breaker.record_success()
        return df

    def get_historical_prices(
        self, symbol: str, start: date, end: date
    ) -> list[PriceObservationDTO]:
        cache_key = f"prices:{symbol}:{start}:{end}"
        cached = self._cache.get(cache_key)
        if cached is not None:
            return [PriceObservationDTO(**row) for row in cached]

        df = self._download(symbol, start, end)
        validate_ohlcv_frame(df, symbol)

        retrieved_at = datetime.now(UTC)
        observations: list[PriceObservationDTO] = []
        field_map = {
            "Open": "open",
            "High": "high",
            "Low": "low",
            "Close": "close",
            "Adj Close": "adj_close",
            "Volume": "volume",
        }
        currency = self._infer_currency(symbol)
        for ts, row in df.iterrows():
            obs_date = ts.date() if hasattr(ts, "date") else ts
            for column, field_name in field_map.items():
                if column not in df.columns:
                    continue
                observations.append(
                    PriceObservationDTO(
                        symbol=symbol,
                        provider=self.name,
                        field=field_name,
                        value=float(row[column]),
                        currency=currency,
                        observation_date=obs_date,
                        retrieved_at=retrieved_at,
                        timezone="UTC",
                        is_adjusted=(field_name == "adj_close"),
                        source_frequency="daily",
                    )
                )
        self._cache.set(
            cache_key, [o.model_dump(mode="json") for o in observations], self._price_ttl
        )
        return observations

    def get_dividends(self, symbol: str, start: date, end: date) -> list[PriceObservationDTO]:
        if not self._breaker.allow_request():
            raise ProviderUnavailableError(f"Circuit open for provider {self.name}")
        self._throttle()
        ticker = self._yf.Ticker(symbol)
        series = ticker.dividends
        retrieved_at = datetime.now(UTC)
        currency = self._infer_currency(symbol)
        results = []
        for ts, value in series.items():
            obs_date = ts.date() if hasattr(ts, "date") else ts
            if obs_date < start or obs_date > end:
                continue
            results.append(
                PriceObservationDTO(
                    symbol=symbol,
                    provider=self.name,
                    field="dividend",
                    value=float(value),
                    currency=currency,
                    observation_date=obs_date,
                    retrieved_at=retrieved_at,
                    timezone="UTC",
                    is_adjusted=False,
                    source_frequency="irregular",
                )
            )
        return results

    def get_splits(self, symbol: str, start: date, end: date) -> list[PriceObservationDTO]:
        if not self._breaker.allow_request():
            raise ProviderUnavailableError(f"Circuit open for provider {self.name}")
        self._throttle()
        ticker = self._yf.Ticker(symbol)
        series = ticker.splits
        retrieved_at = datetime.now(UTC)
        currency = self._infer_currency(symbol)
        results = []
        for ts, value in series.items():
            obs_date = ts.date() if hasattr(ts, "date") else ts
            if obs_date < start or obs_date > end:
                continue
            results.append(
                PriceObservationDTO(
                    symbol=symbol,
                    provider=self.name,
                    field="split_ratio",
                    value=float(value),
                    currency=currency,
                    observation_date=obs_date,
                    retrieved_at=retrieved_at,
                    timezone="UTC",
                    is_adjusted=False,
                    source_frequency="irregular",
                )
            )
        return results

    def search(self, query: str, limit: int = 20) -> list[InstrumentMetadataDTO]:
        # yfinance does not offer a first-class search API; a direct Ticker
        # lookup is used as a pragmatic substitute for the vertical slice.
        # Phase D can swap in a licensed reference-data search endpoint here
        # without touching callers (see docs/data-providers.md).
        metadata = self.get_metadata(query)
        return [metadata] if metadata else []

    def get_metadata(self, symbol: str) -> InstrumentMetadataDTO | None:
        cache_key = f"metadata:{symbol}"
        cached = self._cache.get(cache_key)
        if cached is not None:
            return InstrumentMetadataDTO(**cached)

        if not self._breaker.allow_request():
            raise ProviderUnavailableError(f"Circuit open for provider {self.name}")
        self._throttle()
        try:
            ticker = self._yf.Ticker(symbol)
            info = ticker.info or {}
        except Exception:
            self._breaker.record_failure()
            raise
        if not info or info.get("symbol") is None and info.get("shortName") is None:
            self._breaker.record_success()
            return None
        self._breaker.record_success()

        dto = InstrumentMetadataDTO(
            symbol=symbol,
            name=info.get("shortName") or info.get("longName") or symbol,
            asset_class=_map_quote_type(info.get("quoteType")),
            currency=info.get("currency") or "USD",
            exchange_mic=info.get("exchange"),
            exchange_timezone=info.get("exchangeTimezoneName"),
            country=info.get("country"),
            sector=info.get("sector"),
        )
        self._cache.set(cache_key, dto.model_dump(mode="json"), self._metadata_ttl)
        return dto

    def get_historical_levels(
        self, symbol: str, start: date, end: date
    ) -> list[PriceObservationDTO]:
        return self.get_historical_prices(symbol, start, end)

    def get_historical_rates(
        self, base_currency: str, quote_currency: str, start: date, end: date
    ) -> list[FxObservationDTO]:
        symbol = f"{base_currency}{quote_currency}=X"
        prices = self.get_historical_prices(symbol, start, end)
        retrieved_at = datetime.now(UTC)
        return [
            FxObservationDTO(
                base_currency=base_currency,
                quote_currency=quote_currency,
                provider=self.name,
                rate=p.value,
                observation_date=p.observation_date,
                retrieved_at=retrieved_at,
            )
            for p in prices
            if p.field == "close"
        ]

    @staticmethod
    def _infer_currency(symbol: str) -> str:
        # A real integration would read this from ticker.info["currency"];
        # kept simple here since currency lookup is already covered by
        # get_metadata and callers of get_historical_prices pass the
        # instrument's stored currency downstream in the service layer.
        return "USD"


def _map_quote_type(quote_type: str | None) -> str:
    mapping = {
        "EQUITY": "equity",
        "ETF": "etf",
        "INDEX": "index",
        "CRYPTOCURRENCY": "crypto",
        "CURRENCY": "fx",
        "MUTUALFUND": "fund",
    }
    return mapping.get((quote_type or "").upper(), "equity")
