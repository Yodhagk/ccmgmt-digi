from __future__ import annotations

import uuid
from datetime import datetime, timezone
from decimal import ROUND_HALF_UP, Decimal
from typing import AsyncIterator

import anyio
from sqlalchemy import BigInteger, DateTime, ForeignKey, String, create_engine, event
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, sessionmaker
from sqlalchemy.types import TypeDecorator

from .config import get_settings


class FixedDecimal(TypeDecorator):
    """Exact decimals stored as scaled integers, identical on SQLite and PostgreSQL."""

    impl = BigInteger
    cache_ok = True

    def __init__(self, scale: int = 2):
        super().__init__()
        self.scale = scale

    def process_bind_param(self, value, dialect):
        if value is None:
            return None
        if isinstance(value, float):
            raise TypeError("floats are not allowed for financial values")
        return int(Decimal(value).scaleb(self.scale).to_integral_value(rounding=ROUND_HALF_UP))

    def process_result_value(self, value, dialect):
        return None if value is None else Decimal(value).scaleb(-self.scale)


Money = FixedDecimal(2)
Rate = FixedDecimal(4)


def new_id() -> str:
    return str(uuid.uuid4())


def now() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


class Entity:
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class TenantEntity(Entity):
    org_id: Mapped[str] = mapped_column(ForeignKey("organizations.id"), index=True)


DB_CONNECTIONS = get_settings().db_connections


def make_engine(url: str):
    sqlite = url.startswith("sqlite")
    # An in-memory SQLite database lives in one connection, so it takes no pool settings.
    pool = {} if url in {"sqlite://", "sqlite:///:memory:"} else {"pool_size": DB_CONNECTIONS, "max_overflow": 0}
    engine = create_engine(url, connect_args={"check_same_thread": False} if sqlite else {}, pool_pre_ping=True,
                           **pool)
    if sqlite:
        @event.listens_for(engine, "connect")
        def _fk(dbapi_connection, _record):
            dbapi_connection.execute("PRAGMA foreign_keys=ON")
    return engine


engine = make_engine(get_settings().database_url)
SessionLocal = sessionmaker(engine, expire_on_commit=False)


# Requests that may use the database at once. Two connections stay free for work outside get_db (/health).
request_slots = anyio.Semaphore(DB_CONNECTIONS - 2)


async def get_db() -> AsyncIterator[Session]:
    """One session per request.

    Waiting happens here, on the event loop. A sync dependency let requests wait for a connection while
    holding every worker thread, so the requests that had connections could never finish and free them.
    """
    async with request_slots:
        session = SessionLocal()
        try:
            yield session
        finally:
            session.close()
