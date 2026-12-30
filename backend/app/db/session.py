"""Lazy SQLAlchemy engine and session factory."""

from __future__ import annotations

from collections.abc import Generator
from functools import lru_cache
import logging

from sqlalchemy import Engine, create_engine, text
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings

logger = logging.getLogger(__name__)


def _normalize_database_url(url: str) -> str:
    """Ensure Render-style postgres:// or postgresql:// URLs use psycopg3 driver."""
    if url.startswith("postgres://"):
        return "postgresql+psycopg://" + url[len("postgres://") :]
    if url.startswith("postgresql://"):
        return "postgresql+psycopg://" + url[len("postgresql://") :]
    return url


@lru_cache(maxsize=1)
def get_engine() -> Engine:
    """Create and cache the SQLAlchemy engine using configured DATABASE_URL."""
    settings = get_settings()
    return create_engine(
        _normalize_database_url(settings.database_url),
        pool_pre_ping=True,
        future=True,
    )


def init_db() -> None:
    """Create database tables automatically on startup if they do not exist."""
    import app.db.models  # noqa: F401
    from app.db.base import Base

    engine = get_engine()
    if engine.dialect.name == "postgresql":
        try:
            with engine.begin() as conn:
                conn.execute(text("CREATE EXTENSION IF NOT EXISTS postgis"))
        except Exception as exc:  # pragma: no cover - depends on DB privileges
            logger.warning("Could not ensure postgis extension: %s", exc)

    Base.metadata.create_all(bind=engine, checkfirst=True)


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
