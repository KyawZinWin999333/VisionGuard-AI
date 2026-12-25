from functools import lru_cache
from pathlib import Path
from typing import Generator

from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine, make_url
from sqlalchemy.orm import (
    DeclarativeBase,
    Session,
    sessionmaker,
)
from sqlalchemy.pool import StaticPool

from backend.config import get_settings


class Base(DeclarativeBase):
    """Base class for all database models."""
    pass


def build_engine(database_url: str) -> Engine:
    """Create an engine for SQLite or PostgreSQL."""

    url = make_url(database_url)
    backend_name = url.get_backend_name()

    if backend_name == "sqlite":
        options = {
            "connect_args": {
                "check_same_thread": False,
                "timeout": 10,
            }
        }

        if url.database in (None, "", ":memory:"):
            options["poolclass"] = StaticPool
        else:
            Path(url.database).parent.mkdir(
                parents=True,
                exist_ok=True,
            )

        engine = create_engine(url, **options)

        @event.listens_for(engine, "connect")
        def configure_sqlite(
            dbapi_connection,
            connection_record,
        ):
            cursor = dbapi_connection.cursor()

            try:
                cursor.execute("PRAGMA foreign_keys=ON")
            finally:
                cursor.close()

        return engine

    if backend_name == "postgresql":
        return create_engine(
            url,
            pool_pre_ping=True,
        )

    raise ValueError(
        f"Unsupported database backend: {backend_name}"
    )


@lru_cache
def get_engine() -> Engine:
    settings = get_settings()

    return build_engine(settings.database_url)


@lru_cache
def get_session_factory():
    return sessionmaker(
        bind=get_engine(),
        class_=Session,
        expire_on_commit=False,
    )


def get_db() -> Generator[Session, None, None]:
    """Provide an isolated database session per request."""

    session = get_session_factory()()

    try:
        yield session
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()