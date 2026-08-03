from app.models.instrument import Benchmark


def test_list_benchmarks_returns_seeded_rows(fake_provider_client, auth_headers, db_session):
    db_session.add(Benchmark(symbol="SPY", name="SPDR S&P 500 ETF Trust", currency="USD"))
    db_session.commit()

    resp = fake_provider_client.get("/api/v1/benchmarks", headers=auth_headers)
    assert resp.status_code == 200
    symbols = [b["symbol"] for b in resp.json()]
    assert "SPY" in symbols


def test_list_benchmarks_requires_auth(fake_provider_client):
    resp = fake_provider_client.get("/api/v1/benchmarks")
    assert resp.status_code == 401
