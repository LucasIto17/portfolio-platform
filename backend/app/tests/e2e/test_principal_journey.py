"""End-to-end test of the principal user journey (task 20 acceptance
criteria / Phase C requirement): register -> create portfolio -> add
positions -> retrieve/validate prices -> run analytics (valuation, weights,
returns, risk, benchmark comparison) -> export a report.

Market data is served by a fake in-memory `yfinance`-shaped module so the
test is hermetic (no real network calls) and reproducible.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import app.models  # noqa: F401
from app.api.deps import get_db
from app.api.provider_deps import get_macro_data_provider, get_market_data_provider
from app.db.base import Base
from app.main import app
from app.models.instrument import Benchmark, Currency
from app.providers.yahoo_finance import YahooFinanceProvider
from app.tests.support.fake_market_data import FakeMacroProvider, default_fake_yf_module


@pytest.fixture()
def journey_client():
    engine = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    TestingSessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)
    session = TestingSessionLocal()

    fake_market_provider = YahooFinanceProvider(yf_module=default_fake_yf_module())
    fake_macro_provider = FakeMacroProvider()

    session.add(Currency(code="USD", name="US Dollar", minor_unit_digits=2))
    benchmark = Benchmark(symbol="SPY", name="SPDR S&P 500", currency="USD")
    session.add(benchmark)
    session.commit()

    def _override_get_db():
        yield session

    app.dependency_overrides[get_db] = _override_get_db
    app.dependency_overrides[get_market_data_provider] = lambda: fake_market_provider
    app.dependency_overrides[get_macro_data_provider] = lambda: fake_macro_provider

    client = TestClient(app)
    try:
        yield client, session, benchmark
    finally:
        app.dependency_overrides.clear()
        session.close()
        engine.dispose()


def test_principal_user_journey(journey_client):
    client, session, benchmark = journey_client

    # 1. register + login
    register_resp = client.post(
        "/api/v1/auth/register",
        json={
            "email": "analyst@example.com",
            "password": "correct-horse-battery",
            "full_name": "Jane Analyst",
            "organization_name": "Acme Capital",
        },
    )
    assert register_resp.status_code == 201, register_resp.text

    login_resp = client.post(
        "/api/v1/auth/login",
        json={"email": "analyst@example.com", "password": "correct-horse-battery"},
    )
    assert login_resp.status_code == 200
    token = login_resp.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # 2. create a portfolio
    portfolio_resp = client.post(
        "/api/v1/portfolios",
        json={"name": "Global Growth", "base_currency": "USD", "benchmark_id": str(benchmark.id)},
        headers=headers,
    )
    assert portfolio_resp.status_code == 201, portfolio_resp.text
    portfolio_id = portfolio_resp.json()["id"]

    # 3. add positions (mixing quantity- and market-value-sized entries)
    aapl_resp = client.post(
        f"/api/v1/portfolios/{portfolio_id}/positions",
        json={"symbol": "AAPL", "quantity": "100", "purchase_price": "150.00", "currency": "USD"},
        headers=headers,
    )
    assert aapl_resp.status_code == 201, aapl_resp.text

    msft_resp = client.post(
        f"/api/v1/portfolios/{portfolio_id}/positions",
        json={"symbol": "MSFT", "market_value": "20000", "currency": "USD"},
        headers=headers,
    )
    assert msft_resp.status_code == 201, msft_resp.text
    assert float(msft_resp.json()["quantity"]) > 0

    positions_resp = client.get(f"/api/v1/portfolios/{portfolio_id}/positions", headers=headers)
    assert positions_resp.status_code == 200
    assert len(positions_resp.json()) == 2

    # 4/5/6. retrieve+validate prices, calculate valuation/weights/returns/risk/benchmark
    analytics_resp = client.post(
        f"/api/v1/portfolios/{portfolio_id}/analytics/run", json={}, headers=headers
    )
    assert analytics_resp.status_code == 200, analytics_resp.text
    result = analytics_resp.json()

    assert float(result["nav"]) > 0
    weights = [p["weight"] for p in result["positions"] if p["weight"] is not None]
    assert weights, "expected at least one position to have a resolved weight"
    assert abs(sum(float(w) for w in weights) - 1.0) < 1e-4

    assert result["returns"]["observation_count"] > 0
    assert result["risk"]["annualised_volatility"] is not None
    assert result["risk"]["var_historical"] is not None
    assert result["benchmark"] is not None
    assert result["benchmark"]["benchmark_symbol"] == "SPY"

    for pv in result["positions"]:
        assert pv["quality_status"] in (
            "valid",
            "warning",
            "stale",
            "incomplete",
            "failed",
            "overridden",
        )

    # 7. save a calculation snapshot happens as a side effect of the run; confirm it persisted
    from app.models.calculation import CalculationRun, PortfolioSnapshot

    assert session.query(CalculationRun).count() == 1
    assert session.query(PortfolioSnapshot).count() == 1

    # 8. export the result (CSV and Excel)
    csv_resp = client.get(f"/api/v1/portfolios/{portfolio_id}/export?format=csv", headers=headers)
    assert csv_resp.status_code == 200
    assert csv_resp.headers["content-type"].startswith("text/csv")
    assert b"AAPL" in csv_resp.content

    xlsx_resp = client.get(f"/api/v1/portfolios/{portfolio_id}/export?format=xlsx", headers=headers)
    assert xlsx_resp.status_code == 200
    assert xlsx_resp.content[:2] == b"PK"  # xlsx is a zip archive

    # Cross-tenant isolation: a second organisation cannot see this portfolio.
    client.post(
        "/api/v1/auth/register",
        json={
            "email": "other@example.com",
            "password": "another-horse-battery",
            "full_name": "Other Org User",
            "organization_name": "Other Capital",
        },
    )
    other_login = client.post(
        "/api/v1/auth/login",
        json={"email": "other@example.com", "password": "another-horse-battery"},
    )
    other_headers = {"Authorization": f"Bearer {other_login.json()['access_token']}"}
    isolation_resp = client.get(f"/api/v1/portfolios/{portfolio_id}", headers=other_headers)
    assert isolation_resp.status_code == 404

    # Audit log recorded the mutating actions.
    from app.models.audit import AuditEvent

    actions = {e.action for e in session.query(AuditEvent).all()}
    assert {"portfolio.create", "position.create", "analytics.run", "report.export"}.issubset(
        actions
    )
