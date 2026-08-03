# Data Provider Strategy

## Design principle

No business logic, calculation code, or API route imports `yfinance` or a FRED
client directly. Everything goes through the abstract interfaces in
`backend/app/providers/base.py`:

- `MarketDataProvider` — historical OHLCV, adjusted/unadjusted close, dividends, splits.
- `InstrumentReferenceProvider` — symbol search, metadata, exchange/currency.
- `FXDataProvider` — currency pair historical/spot rates.
- `MacroDataProvider` — named macro series with metadata (frequency, units, source).
- `BenchmarkDataProvider` — benchmark/index level series.

Adapters are wired via FastAPI dependency injection (`app/api/deps.py`), so a
licensed vendor adapter can be substituted by changing one factory function —
no changes to `services/`, `calc/`, or `api/routes/` are required.

## Yahoo Finance adapter (development / non-critical use only)

Implemented in `backend/app/providers/yahoo_finance.py` using `yfinance`.

Explicitly **not** claimed: real-time/Level-1 quotes, institutional SLA,
guaranteed corporate-action completeness. The UI displays
"Delayed / unofficial data — Yahoo Finance" wherever Yahoo-sourced values are
shown.

Resilience controls implemented:
- Timeout (`httpx`/`yfinance` session timeout, default 10s).
- Retry with exponential backoff + jitter (`tenacity`, max 4 attempts).
- In-process + Redis caching (TTL configurable, default 15 min for prices,
  24h for instrument metadata).
- Rate limiting (token bucket per-process) to avoid hammering the free endpoint.
- Batching of multi-symbol requests where the library supports it.
- Circuit breaker (`pybreaker`-style: opens after N consecutive failures,
  half-open probe after cooldown) so a Yahoo outage degrades gracefully
  (cached/stale data + a visible provider-status banner) instead of cascading
  failures through the API.
- Schema validation of the returned frame (`pandera`-style checks in
  `providers/validation.py`): monotonic dates, no duplicate `(symbol, date)`,
  numeric columns actually numeric, no negative prices/volumes.
- Duplicate and stale-data detection writes `data_quality_incidents` rows.
- Every observation stored with `provider`, `retrieved_at`, `timezone`,
  `is_adjusted`, `source_frequency`, `quality_status` — see `docs/methodology.md`.

## FRED adapter

Implemented in `backend/app/providers/fred.py`:
- Keyless path: public `https://fred.stlouisfed.org/graph/fredgraph.csv?id=SERIES`
  CSV endpoint for series explicitly present in the configurable catalogue
  (`backend/app/core/macro_catalogue.py` / DB table, not hard-coded in
  business logic).
- Keyed path: official FRED API (`https://api.stlouisfed.org/fred/...`) used
  automatically when `FRED_API_KEY` is set, giving richer metadata (release
  dates, vintages).
- Curated starter catalogue: `DFF` (effective fed funds), `DGS3MO`/`DGS2`/
  `DGS10`/`DGS30` (Treasury yields), `CPIAUCSL` (CPI), `UNRATE`
  (unemployment), `INDPRO` (industrial production), `GDPC1` (real GDP),
  `BAMLH0A0HYM2` (high-yield OAS credit spread), `NFCI` (financial conditions),
  `USREC` (NBER recession indicator), `M2SL` (money supply), `MORTGAGE30US`
  (30Y mortgage rate).

## Production provider migration

To replace Yahoo/FRED with a licensed source (Bloomberg, LSEG/Refinitiv,
FactSet, ICE Data, Morningstar, S&P Capital IQ, Nasdaq Data Link, Polygon,
Tiingo, etc.):

1. Implement the four/five interfaces in `providers/base.py` against the
   vendor SDK/API in a new module, e.g. `providers/bloomberg.py`.
2. Map vendor fields to the canonical `PriceObservation` / `MacroObservation`
   Pydantic schemas — no downstream code changes.
3. Update the dependency-injection factory in `app/api/deps.py` (and the
   Celery task factory in `app/workers/tasks.py`) to construct the new adapter,
   gated by an environment variable (e.g. `MARKET_DATA_PROVIDER=bloomberg`).
4. Add adapter-specific integration tests with vendor sandbox/mocked responses
   following the pattern in `backend/app/tests/integration/test_yahoo_provider.py`.
5. Update `docs/methodology.md` provenance language and the UI's data-source
   disclosure banner.

No compatibility with any licensed vendor is claimed today — this section is a
documented migration path, not an implemented adapter.
