"""FRED adapter: keyless public CSV endpoint by default, official API when
`FRED_API_KEY` is configured. See docs/data-providers.md for the curated
macro-series catalogue (stored in `macro_series_definitions`, never
hard-coded into calculation logic).
"""

from __future__ import annotations

import csv
import io
from datetime import UTC, date, datetime

import httpx
from tenacity import retry, stop_after_attempt, wait_exponential_jitter

from app.core.cache import CacheBackend, InMemoryTTLCache
from app.providers.base import MacroDataProvider
from app.providers.circuit_breaker import CircuitBreaker
from app.providers.schemas import MacroObservationDTO, MacroSeriesMetadataDTO

PROVIDER_NAME = "fred"
FRED_CSV_URL = "https://fred.stlouisfed.org/graph/fredgraph.csv"
FRED_API_URL = "https://api.stlouisfed.org/fred/series/observations"


class FREDProviderError(RuntimeError):
    pass


class FREDProvider(MacroDataProvider):
    name = PROVIDER_NAME

    def __init__(
        self,
        api_key: str | None = None,
        http_client: httpx.Client | None = None,
        cache: CacheBackend | None = None,
        cache_ttl_seconds: int = 3600,
        circuit_breaker: CircuitBreaker | None = None,
    ) -> None:
        self._api_key = api_key
        self._client = http_client or httpx.Client(timeout=10.0)
        self._cache = cache or InMemoryTTLCache()
        self._cache_ttl = cache_ttl_seconds
        self._breaker = circuit_breaker or CircuitBreaker()

    def get_series_metadata(self, series_code: str) -> MacroSeriesMetadataDTO | None:
        # The keyless CSV endpoint carries no metadata; when FRED_API_KEY is
        # configured the richer /series endpoint could populate this fully.
        # For the vertical slice, metadata is sourced from the curated
        # `macro_series_definitions` table (see app/core/macro_catalogue.py),
        # not fabricated here.
        return None

    @retry(
        stop=stop_after_attempt(4), wait=wait_exponential_jitter(initial=0.5, max=8), reraise=True
    )
    def _fetch_csv(self, series_code: str) -> str:
        if not self._breaker.allow_request():
            raise FREDProviderError(f"Circuit open for provider {self.name}")
        try:
            response = self._client.get(FRED_CSV_URL, params={"id": series_code})
            response.raise_for_status()
        except Exception:
            self._breaker.record_failure()
            raise
        self._breaker.record_success()
        return response.text

    def get_series_observations(
        self, series_code: str, start: date, end: date
    ) -> list[MacroObservationDTO]:
        cache_key = f"macro:{series_code}:{start}:{end}"
        cached = self._cache.get(cache_key)
        if cached is not None:
            return [MacroObservationDTO(**row) for row in cached]

        if self._api_key:
            observations = self._fetch_via_api(series_code, start, end)
        else:
            observations = self._fetch_via_csv(series_code, start, end)

        self._cache.set(
            cache_key, [o.model_dump(mode="json") for o in observations], self._cache_ttl
        )
        return observations

    def _fetch_via_csv(self, series_code: str, start: date, end: date) -> list[MacroObservationDTO]:
        raw = self._fetch_csv(series_code)
        retrieved_at = datetime.now(UTC)
        reader = csv.reader(io.StringIO(raw))
        header = next(reader, None)
        if header is None or len(header) < 2:
            raise FREDProviderError(f"Unexpected FRED CSV format for {series_code}")

        observations: list[MacroObservationDTO] = []
        for row in reader:
            if len(row) < 2:
                continue
            date_str, value_str = row[0], row[1]
            if value_str in (".", ""):
                continue  # FRED's marker for a missing observation — skipped, never coerced to 0.
            try:
                obs_date = datetime.strptime(date_str, "%Y-%m-%d").date()
                value = float(value_str)
            except ValueError:
                continue
            if obs_date < start or obs_date > end:
                continue
            observations.append(
                MacroObservationDTO(
                    series_code=series_code,
                    value=value,
                    observation_date=obs_date,
                    release_date=None,
                    retrieved_at=retrieved_at,
                )
            )
        return observations

    @retry(
        stop=stop_after_attempt(4), wait=wait_exponential_jitter(initial=0.5, max=8), reraise=True
    )
    def _fetch_via_api(self, series_code: str, start: date, end: date) -> list[MacroObservationDTO]:
        if not self._breaker.allow_request():
            raise FREDProviderError(f"Circuit open for provider {self.name}")
        try:
            response = self._client.get(
                FRED_API_URL,
                params={
                    "series_id": series_code,
                    "api_key": self._api_key,
                    "file_type": "json",
                    "observation_start": start.isoformat(),
                    "observation_end": end.isoformat(),
                },
            )
            response.raise_for_status()
            payload = response.json()
        except Exception:
            self._breaker.record_failure()
            raise
        self._breaker.record_success()

        retrieved_at = datetime.now(UTC)
        observations = []
        for item in payload.get("observations", []):
            if item.get("value") in (".", "", None):
                continue
            observations.append(
                MacroObservationDTO(
                    series_code=series_code,
                    value=float(item["value"]),
                    observation_date=datetime.strptime(item["date"], "%Y-%m-%d").date(),
                    release_date=None,
                    retrieved_at=retrieved_at,
                )
            )
        return observations
