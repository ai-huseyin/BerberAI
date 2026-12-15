"""Lazy SQLAlchemy engine and session factory."""

from __future__ import annotations

from collections.abc import Generator
from functools import lru_cache

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings


@lru_cache(maxsize=1)
def get_engine() -> Engine:
    """Create and cache the SQLAlchemy engine using configured DATABASE_URL."""
    settings = get_settings()
    return create_engine(
        settings.database_url,
        pool_pre_ping=True,
        future=True,
    )


@lru_cache(maxsize=1)
def get_session_factory() -> sessionmaker[Session]:
    """Return cached SQLAlchemy sessionmaker."""
    return sessionmaker(
        bind=get_engine(), autoflush=False, autocommit=False, expire_on_commit=False
    )


def get_db_session() -> Generator[Session, None, None]:
    """Yield a database session per request and ensure cleanup."""
    session = get_session_factory()()
    try:
        yield session
    finally:
        session.close()
