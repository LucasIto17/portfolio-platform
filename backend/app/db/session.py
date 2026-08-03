"""Synchronous SQLAlchemy session factory.

Synchronous engine is used for the vertical slice (simpler transaction
semantics for the calculation-heavy service layer, which is CPU-bound via
NumPy/pandas anyway and gains little from async DB I/O). The async engine URL
is kept in settings for a documented future migration of the read-heavy
endpoints.
"""

from collections.abc import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings

settings = get_settings()

engine = create_engine(settings.database_url, pool_pre_ping=True, future=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
