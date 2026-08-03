import os

os.environ.setdefault("DATABASE_URL", "sqlite:///:memory:")
os.environ.setdefault("JWT_SECRET_KEY", "test-secret-not-for-production")

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import app.models  # noqa: F401  registers all tables on Base.metadata
from app.db.base import Base


@pytest.fixture(autouse=True)
def _reset_rate_limiters():
    from app.api.deps import reset_rate_limiters

    reset_rate_limiters()
    yield


@pytest.fixture()
def db_session():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    TestingSessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()
        engine.dispose()


@pytest.fixture()
def seed_currency(db_session):
    from app.models.instrument import Currency

    usd = Currency(code="USD", name="US Dollar", minor_unit_digits=2)
    db_session.add(usd)
    db_session.flush()
    return usd


@pytest.fixture()
def app_client(db_session):
    from fastapi.testclient import TestClient

    from app.api.deps import get_db
    from app.main import app

    def _override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = _override_get_db
    client = TestClient(app)
    try:
        yield client
    finally:
        app.dependency_overrides.clear()


@pytest.fixture()
def fake_provider_client(db_session, seed_currency):
    """A TestClient wired to `db_session` plus fake, hermetic market/macro
    data providers (AAPL/MSFT/SPY) — for integration tests that exercise
    positions/analytics without touching the real network.
    """
    from fastapi.testclient import TestClient

    from app.api.deps import get_db
    from app.api.provider_deps import get_macro_data_provider, get_market_data_provider
    from app.main import app
    from app.providers.yahoo_finance import YahooFinanceProvider
    from app.tests.support.fake_market_data import FakeMacroProvider, default_fake_yf_module

    fake_market_provider = YahooFinanceProvider(yf_module=default_fake_yf_module())
    fake_macro_provider = FakeMacroProvider()

    def _override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = _override_get_db
    app.dependency_overrides[get_market_data_provider] = lambda: fake_market_provider
    app.dependency_overrides[get_macro_data_provider] = lambda: fake_macro_provider

    client = TestClient(app)
    try:
        yield client
    finally:
        app.dependency_overrides.clear()


@pytest.fixture()
def auth_headers(fake_provider_client):
    fake_provider_client.post(
        "/api/v1/auth/register",
        json={
            "email": "analyst@example.com",
            "password": "correct-horse-battery",
            "full_name": "Jane Analyst",
            "organization_name": "Acme Capital",
        },
    )
    login = fake_provider_client.post(
        "/api/v1/auth/login",
        json={"email": "analyst@example.com", "password": "correct-horse-battery"},
    )
    token = login.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}
