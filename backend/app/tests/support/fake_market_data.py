"""Shared fake `yfinance`-shaped test double, used by integration and e2e
tests so no test ever makes a real network call to Yahoo Finance.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from app.providers.base import MacroDataProvider


class FakeTicker:
    def __init__(self, history_df: pd.DataFrame, info: dict):
        self._history_df = history_df
        self.info = info
        self.dividends = pd.Series(dtype=float)
        self.splits = pd.Series(dtype=float)

    def history(self, start, end, auto_adjust=False):
        return self._history_df


class FakeYFModule:
    def __init__(self, tickers: dict[str, FakeTicker]):
        self._tickers = tickers

    def Ticker(self, symbol: str):
        # Real yfinance never raises for an unknown symbol: it returns a
        # Ticker whose `.info`/`.history()` are empty. Mirror that so
        # `get_metadata`'s "no data" branch is what tests actually exercise.
        if symbol not in self._tickers:
            return FakeTicker(pd.DataFrame(), {})
        return self._tickers[symbol]


class FakeMacroProvider(MacroDataProvider):
    name = "fake_macro"

    def get_series_metadata(self, series_code):
        return None

    def get_series_observations(self, series_code, start, end):
        return []


def synthetic_price_frame(seed: int, n_days: int = 400, start_price: float = 100.0) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    dates = pd.bdate_range(end=pd.Timestamp.today().normalize(), periods=n_days)
    daily_returns = rng.normal(0.0004, 0.012, size=n_days)
    prices = start_price * np.cumprod(1 + daily_returns)
    return pd.DataFrame(
        {
            "Open": prices * 0.998,
            "High": prices * 1.01,
            "Low": prices * 0.99,
            "Close": prices,
            "Adj Close": prices,
            "Volume": rng.integers(1_000_000, 5_000_000, size=n_days),
        },
        index=dates,
    )


def default_fake_yf_module() -> FakeYFModule:
    return FakeYFModule(
        {
            "AAPL": FakeTicker(
                synthetic_price_frame(seed=1, start_price=180.0),
                {"shortName": "Apple Inc.", "quoteType": "EQUITY", "currency": "USD"},
            ),
            "MSFT": FakeTicker(
                synthetic_price_frame(seed=2, start_price=400.0),
                {"shortName": "Microsoft Corp.", "quoteType": "EQUITY", "currency": "USD"},
            ),
            "SPY": FakeTicker(
                synthetic_price_frame(seed=3, start_price=500.0),
                {"shortName": "SPDR S&P 500", "quoteType": "ETF", "currency": "USD"},
            ),
        }
    )
