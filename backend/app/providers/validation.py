"""Validation of raw provider responses before they become
`PriceObservationDTO`s. Catches the failure modes the task brief calls out
explicitly: duplicates, non-monotonic dates, non-numeric columns, negative
prices/volumes — never coerced, always raised or flagged.
"""

from __future__ import annotations

import pandas as pd


class ProviderSchemaError(ValueError):
    pass


REQUIRED_OHLCV_COLUMNS = {"Open", "High", "Low", "Close", "Volume"}


def validate_ohlcv_frame(df: pd.DataFrame, symbol: str) -> None:
    if df.empty:
        raise ProviderSchemaError(f"Empty price frame returned for {symbol}")

    missing = REQUIRED_OHLCV_COLUMNS - set(df.columns)
    if missing:
        raise ProviderSchemaError(f"Price frame for {symbol} missing columns: {missing}")

    if not isinstance(df.index, pd.DatetimeIndex):
        raise ProviderSchemaError(f"Price frame for {symbol} does not have a DatetimeIndex")

    if df.index.has_duplicates:
        raise ProviderSchemaError(f"Duplicate observation dates in price frame for {symbol}")

    if not df.index.is_monotonic_increasing:
        raise ProviderSchemaError(f"Non-monotonic observation dates in price frame for {symbol}")

    for col in REQUIRED_OHLCV_COLUMNS:
        if not pd.api.types.is_numeric_dtype(df[col]):
            raise ProviderSchemaError(f"Column {col} in price frame for {symbol} is not numeric")

    price_cols = ["Open", "High", "Low", "Close"]
    if (df[price_cols] < 0).any().any():
        raise ProviderSchemaError(f"Negative price detected in price frame for {symbol}")

    if (df["Volume"] < 0).any():
        raise ProviderSchemaError(f"Negative volume detected in price frame for {symbol}")


def detect_extreme_returns(close: pd.Series, threshold: float = 0.5) -> pd.Series:
    """Flags single-day moves exceeding `threshold` (50% default) so the
    caller can log a data-quality incident. Does not remove the data point —
    an extreme move can be genuine (e.g. a real crash) and must not be
    silently dropped.
    """
    returns = close.pct_change().dropna()
    return returns[returns.abs() > threshold]


def detect_stale_prices(
    observation_dates: pd.DatetimeIndex, as_of: pd.Timestamp, max_gap_days: int
) -> bool:
    if len(observation_dates) == 0:
        return True
    latest = observation_dates.max()
    return (as_of - latest).days > max_gap_days
