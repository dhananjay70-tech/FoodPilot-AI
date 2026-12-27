from collections.abc import Generator

from fastapi import HTTPException, status
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import settings
from app.core.db_url import engine_args


class Base(DeclarativeBase):
    """Declarative base class for all ORM models."""


class DatabaseUnavailableError(RuntimeError):
    """Raised when the database is not configured or unreachable."""


def _build_engine() -> Engine | None:
    if not settings.database_url:
        return None
    url, connect_args = engine_args(settings.database_url)
    # Supabase's session pooler allows 15 connections in total, shared by every
    # process: at most 7 here keeps the backend and MCP server within it. Extra
    # requests wait up to pool_timeout for a free connection.
    return create_engine(
        url,
        connect_args=connect_args,
        pool_pre_ping=True,
        pool_size=3,
        max_overflow=4,
        pool_timeout=30,
    )


engine: Engine | None = _build_engine()
SessionLocal: sessionmaker[Session] | None = (
    sessionmaker(bind=engine, autoflush=False, autocommit=False) if engine else None
)


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency that yields a database session."""
    if SessionLocal is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database is not configured",
        )
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def verify_connection() -> None:
    """Verify the PostgreSQL connection by executing a trivial query."""
    if engine is None:
        raise DatabaseUnavailableError("Database is not configured")
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
    except Exception as exc:
        raise DatabaseUnavailableError("Database connection failed") from exc
