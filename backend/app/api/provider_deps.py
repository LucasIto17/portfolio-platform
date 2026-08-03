"""FastAPI dependency factories for market/macro data providers.

This is the ONE place that constructs a concrete `YahooFinanceProvider` /
`FREDProvider`. Swapping to a licensed vendor means changing these two
functions (and the `MARKET_DATA_PROVIDER` / `MACRO_DATA_PROVIDER` env vars
that could gate the choice) — no other module ever imports a vendor SDK
directly. See docs/data-providers.md.
"""

from __future__ import annotations

from functools import lru_cache

from app.core.cache import InMemoryTTLCache
from app.core.config import get_settings
from app.providers.circuit_breaker import CircuitBreaker
from app.providers.fred import FREDProvider
from app.providers.yahoo_finance import YahooFinanceProvider


@lru_cache
def get_market_data_provider() -> YahooFinanceProvider:
    settings = get_settings()
    return YahooFinanceProvider(
        cache=InMemoryTTLCache(),
        price_cache_ttl_seconds=settings.price_cache_ttl_seconds,
        metadata_cache_ttl_seconds=settings.instrument_cache_ttl_seconds,
        circuit_breaker=CircuitBreaker(
            failure_threshold=settings.circuit_breaker_fail_threshold,
            reset_seconds=settings.circuit_breaker_reset_seconds,
        ),
    )


@lru_cache
def get_macro_data_provider() -> FREDProvider:
    settings = get_settings()
    return FREDProvider(
        api_key=settings.fred_api_key,
        cache=InMemoryTTLCache(),
        circuit_breaker=CircuitBreaker(
            failure_threshold=settings.circuit_breaker_fail_threshold,
            reset_seconds=settings.circuit_breaker_reset_seconds,
        ),
    )
