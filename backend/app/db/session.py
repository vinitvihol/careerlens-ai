from collections.abc import Generator
import logging
from typing import Literal

from fastapi import HTTPException
from sqlalchemy import Engine, create_engine, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings

logger = logging.getLogger(__name__)

DatabaseStatus = Literal["connected", "disconnected", "not_configured"]


def normalize_database_url(database_url: str) -> str:
    """Ensure plain postgresql:// or postgres:// URLs use the psycopg 3 driver."""
    if database_url.startswith("postgres://"):
        return "postgresql+psycopg://" + database_url.removeprefix("postgres://")
    if database_url.startswith("postgresql://"):
        return "postgresql+psycopg://" + database_url.removeprefix("postgresql://")
    return database_url


def create_db_engine(database_url: str) -> Engine:
    """Create a SQLAlchemy engine with pre-ping enabled."""
    return create_engine(
        normalize_database_url(database_url),
        pool_pre_ping=True,
    )


_settings = get_settings()
engine: Engine | None = (
    create_db_engine(_settings.DATABASE_URL) if _settings.DATABASE_URL else None
)
SessionLocal: sessionmaker[Session] | None = (
    sessionmaker(autocommit=False, autoflush=False, bind=engine)
    if engine is not None
    else None
)


def get_db() -> Generator[Session, None, None]:
    """Yield a SQLAlchemy database session for FastAPI route dependencies."""
    if SessionLocal is None:
        raise HTTPException(
            status_code=503,
            detail="Database is not configured.",
        )

    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def check_database_connection(database_url: str | None = None) -> DatabaseStatus:
    """Verify PostgreSQL connectivity using a lightweight SELECT 1 query."""
    target_url = database_url if database_url is not None else get_settings().DATABASE_URL
    if not target_url:
        return "not_configured"

    use_shared_engine = (
        engine is not None
        and _settings.DATABASE_URL is not None
        and target_url == _settings.DATABASE_URL
    )

    target_engine = engine if use_shared_engine else create_db_engine(target_url)
    try:
        with target_engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        return "connected"
    except SQLAlchemyError as exc:
        logger.warning("Database health check failed: %s", type(exc).__name__)
        return "disconnected"
    finally:
        if not use_shared_engine:
            target_engine.dispose()
