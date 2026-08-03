from datetime import date

import httpx
import pytest
import respx

from app.providers.fred import FREDProvider

SAMPLE_CSV = "DATE,DGS10\n2024-01-01,4.00\n2024-01-02,.\n2024-01-03,4.05\n"


@respx.mock
def test_fred_keyless_csv_parses_observations_and_skips_missing_marker():
    respx.get("https://fred.stlouisfed.org/graph/fredgraph.csv").mock(
        return_value=httpx.Response(200, text=SAMPLE_CSV)
    )
    provider = FREDProvider(http_client=httpx.Client())
    observations = provider.get_series_observations("DGS10", date(2024, 1, 1), date(2024, 1, 31))

    assert len(observations) == 2  # the "." row must be skipped, not coerced to 0
    assert observations[0].value == 4.00
    assert observations[1].value == 4.05
    assert all(o.series_code == "DGS10" for o in observations)


@respx.mock
def test_fred_keyed_api_path_used_when_api_key_present():
    respx.get("https://api.stlouisfed.org/fred/series/observations").mock(
        return_value=httpx.Response(
            200,
            json={
                "observations": [
                    {"date": "2024-01-01", "value": "4.00"},
                    {"date": "2024-01-02", "value": "."},
                ]
            },
        )
    )
    provider = FREDProvider(api_key="FAKEKEY", http_client=httpx.Client())
    observations = provider.get_series_observations("DGS10", date(2024, 1, 1), date(2024, 1, 31))

    assert len(observations) == 1
    assert observations[0].value == 4.00


@respx.mock
def test_fred_provider_raises_after_repeated_failures_not_silent():
    respx.get("https://fred.stlouisfed.org/graph/fredgraph.csv").mock(
        return_value=httpx.Response(500)
    )
    provider = FREDProvider(http_client=httpx.Client())
    with pytest.raises(httpx.HTTPStatusError):
        provider.get_series_observations("DGS10", date(2024, 1, 1), date(2024, 1, 31))
