"""Idempotent seed script: default roles, currencies, macro-series catalogue,
a demo organisation/user, and a demo portfolio with a few positions.

Run with:  python scripts/seed.py
(or, inside Docker Compose:  docker compose exec backend python scripts/seed.py)

Safe to re-run: every insert checks for an existing row first.
"""

from __future__ import annotations

import sys
from datetime import UTC, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.macro_catalogue import STARTER_MACRO_CATALOGUE  # noqa: E402
from app.db.session import SessionLocal  # noqa: E402
from app.models.enums import RoleName  # noqa: E402
from app.models.instrument import Benchmark, Currency  # noqa: E402
from app.models.market_data import MacroSeriesDefinition  # noqa: E402
from app.schemas.portfolio import PortfolioCreate  # noqa: E402
from app.schemas.position import PositionCreate  # noqa: E402
from app.schemas.user import UserRegister  # noqa: E402
from app.services import (  # noqa: E402
    auth_service,
    portfolio_service,
    position_service,
)
from app.services.auth_service import EmailAlreadyRegisteredError  # noqa: E402

DEMO_ORG_NAME = "Acme Demo Capital"
DEMO_EMAIL = "demo@acme-demo-capital.com"
DEMO_PASSWORD = "demo-password-change-me"
DEMO_CURRENCIES = ["USD", "EUR", "GBP", "JPY", "CHF"]
DEMO_INSTRUMENTS = [
    ("AAPL", "10", "150.00"),
    ("MSFT", "8", "300.00"),
    ("GOOGL", "5", "120.00"),
]


def seed_currencies(db) -> None:
    for code in DEMO_CURRENCIES:
        existing = db.query(Currency).filter(Currency.code == code).one_or_none()
        if existing is None:
            db.add(Currency(code=code, name=code, minor_unit_digits=2 if code != "JPY" else 0))
    db.commit()
    print(f"Seeded currencies: {DEMO_CURRENCIES}")


def seed_roles(db) -> None:
    auth_service.ensure_default_roles(db)
    db.commit()
    print(f"Seeded roles: {[r.value for r in RoleName]}")


def seed_macro_catalogue(db) -> None:
    for entry in STARTER_MACRO_CATALOGUE:
        existing = (
            db.query(MacroSeriesDefinition)
            .filter(MacroSeriesDefinition.series_code == entry["series_code"])
            .one_or_none()
        )
        if existing is None:
            db.add(MacroSeriesDefinition(provider="fred", is_active=True, **entry))
    db.commit()
    print(f"Seeded {len(STARTER_MACRO_CATALOGUE)} macro series definitions")


def seed_benchmark(db) -> Benchmark:
    benchmark = db.query(Benchmark).filter(Benchmark.symbol == "SPY").one_or_none()
    if benchmark is None:
        benchmark = Benchmark(symbol="SPY", name="SPDR S&P 500 ETF Trust", currency="USD")
        db.add(benchmark)
        db.commit()
        db.refresh(benchmark)
        print("Seeded benchmark: SPY")
    return benchmark


def seed_demo_org_and_user(db):
    try:
        user = auth_service.register_user(
            db,
            UserRegister(
                email=DEMO_EMAIL,
                password=DEMO_PASSWORD,
                full_name="Demo Portfolio Manager",
                organization_name=DEMO_ORG_NAME,
            ),
        )
        db.commit()
        print(f"Created demo user {DEMO_EMAIL} in organisation '{DEMO_ORG_NAME}'")
    except EmailAlreadyRegisteredError:
        db.rollback()
        from app.models.user import User

        user = db.query(User).filter(User.email == DEMO_EMAIL).one()
        print(f"Demo user {DEMO_EMAIL} already exists, reusing")
    return user


def seed_demo_portfolio(db, user, benchmark):
    from app.models.portfolio import Portfolio

    existing = (
        db.query(Portfolio)
        .filter(
            Portfolio.organization_id == user.organization_id,
            Portfolio.name == "Demo Global Growth",
        )
        .one_or_none()
    )
    if existing is not None:
        print("Demo portfolio already exists, skipping position seeding")
        return existing

    portfolio = portfolio_service.create_portfolio(
        db,
        user.organization_id,
        user.id,
        PortfolioCreate(
            name="Demo Global Growth",
            description="Seeded demo portfolio for local development and evaluation",
            base_currency="USD",
            benchmark_id=benchmark.id,
        ),
    )
    db.commit()

    provider = None
    try:
        from app.providers.yahoo_finance import YahooFinanceProvider

        provider = YahooFinanceProvider()
    except Exception as exc:  # noqa: BLE001
        print(f"Could not initialise Yahoo Finance provider (network unavailable?): {exc}")

    for symbol, quantity, purchase_price in DEMO_INSTRUMENTS:
        if provider is None:
            print(f"Skipping position {symbol}: no market data provider available")
            continue
        try:
            position_service.add_position(
                db,
                portfolio,
                user.id,
                provider,
                PositionCreate(
                    symbol=symbol, quantity=quantity, purchase_price=purchase_price, currency="USD"
                ),
            )
            db.commit()
            print(f"Added demo position: {symbol} x {quantity}")
        except Exception as exc:  # noqa: BLE001
            db.rollback()
            print(f"Could not add demo position {symbol} (likely no network access): {exc}")

    return portfolio


def main() -> None:
    db = SessionLocal()
    try:
        seed_roles(db)
        seed_currencies(db)
        seed_macro_catalogue(db)
        benchmark = seed_benchmark(db)
        user = seed_demo_org_and_user(db)
        seed_demo_portfolio(db, user, benchmark)
        print("\nSeed complete.")
        print(f"Demo login: {DEMO_EMAIL} / {DEMO_PASSWORD}")
        print(f"(seeded at {datetime.now(UTC).isoformat()})")
    finally:
        db.close()


if __name__ == "__main__":
    main()
