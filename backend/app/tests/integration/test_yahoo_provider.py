from datetime import date

import pandas as pd
import pytest

from app.providers.circuit_breaker import CircuitBreaker
from app.providers.validation import ProviderSchemaError
from app.providers.yahoo_finance import ProviderUnavailableError, YahooFinanceProvider


class FakeTicker:
    def __init__(
        self, symbol: str, history_df: pd.DataFrame | None, info: dict | None, fail: bool = False
    ):
        self.symbol = symbol
        self._history_df = history_df
        self.info = info or {}
        self._fail = fail
        self.dividends = pd.Series([0.24], index=pd.DatetimeIndex(["2024-01-15"]))
        self.splits = pd.Series(dtype=float)

    def history(self, start, end, auto_adjust=False):
        if self._fail:
            raise RuntimeError("simulated network failure")
        return self._history_df


class FakeYFModule:
    def __init__(self, tickers: dict[str, FakeTicker]):
        self._tickers = tickers

    def Ticker(self, symbol: str):
        return self._tickers[symbol]


def _good_history_frame() -> pd.DataFrame:
    idx = pd.DatetimeIndex(["2024-01-01", "2024-01-02", "2024-01-03"])
    return pd.DataFrame(
        {
            "Open": [100.0, 101.0, 102.0],
            "High": [102.0, 103.0, 104.0],
            "Low": [99.0, 100.0, 101.0],
            "Close": [101.0, 102.0, 103.0],
            "Adj Close": [101.0, 102.0, 103.0],
            "Volume": [1000, 1100, 1200],
        },
        index=idx,
    )


def test_get_historical_prices_returns_all_fields_and_caches():
    fake = FakeYFModule({"AAPL": FakeTicker("AAPL", _good_history_frame(), {"currency": "USD"})})
    provider = YahooFinanceProvider(yf_module=fake)

    observations = provider.get_historical_prices("AAPL", date(2024, 1, 1), date(2024, 1, 3))
    fields = {o.field for o in observations}
    assert {"open", "high", "low", "close", "adj_close", "volume"}.issubset(fields)
    assert len(observations) == 3 * 6

    # Second call should be served from cache without touching the fake ticker again.
    fake._tickers["AAPL"].history = lambda *a, **k: (_ for _ in ()).throw(
        AssertionError("should not re-fetch")
    )
    cached = provider.get_historical_prices("AAPL", date(2024, 1, 1), date(2024, 1, 3))
    assert len(cached) == len(observations)


def test_invalid_frame_raises_schema_error_not_silently_accepted():
    bad_frame = _good_history_frame()
    bad_frame.loc[bad_frame.index[0], "Close"] = -5.0  # negative price is invalid
    fake = FakeYFModule({"BAD": FakeTicker("BAD", bad_frame, {})})
    provider = YahooFinanceProvider(yf_module=fake)

    with pytest.raises(ProviderSchemaError):
        provider.get_historical_prices("BAD", date(2024, 1, 1), date(2024, 1, 3))


def test_circuit_breaker_opens_after_repeated_failures():
    fake = FakeYFModule({"FAIL": FakeTicker("FAIL", None, {}, fail=True)})
    breaker = CircuitBreaker(failure_threshold=2, reset_seconds=60)
    provider = YahooFinanceProvider(yf_module=fake, circuit_breaker=breaker)

    # Each external call retries internally (tenacity), which is enough
    # failed attempts to trip a threshold of 2 well within one call. The
    # final reraised error is whichever came from the last retry attempt:
    # the simulated network failure itself, or the breaker rejecting the
    # attempt once it has already tripped open.
    with pytest.raises((RuntimeError, ProviderUnavailableError)):
        provider.get_historical_prices("FAIL", date(2024, 1, 1), date(2024, 1, 3))

    assert breaker.state.value == "open"
    with pytest.raises(ProviderUnavailableError):
        provider.get_historical_prices("FAIL", date(2024, 1, 1), date(2024, 1, 3))


def test_get_metadata_maps_quote_type_to_asset_class():
    fake = FakeYFModule(
        {
            "SPY": FakeTicker(
                "SPY", None, {"shortName": "SPDR S&P 500", "quoteType": "ETF", "currency": "USD"}
            )
        }
    )
    provider = YahooFinanceProvider(yf_module=fake)
    metadata = provider.get_metadata("SPY")
    assert metadata is not None
    assert metadata.asset_class == "etf"
    assert metadata.name == "SPDR S&P 500"
