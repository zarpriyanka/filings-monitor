"""Database table mapping (like a JPA entity) and session setup."""

from datetime import date, datetime
from functools import lru_cache

from sqlalchemy import create_engine, func
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column

from shared.config import get_settings


class Base(DeclarativeBase):
    pass


class Release(Base):
    __tablename__ = "releases"

    id: Mapped[int] = mapped_column(primary_key=True)
    release_number: Mapped[str] = mapped_column(unique=True)
    title: Mapped[str]
    published_on: Mapped[date]
    url: Mapped[str]
    body: Mapped[str]
    s3_key: Mapped[str]
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(server_default=func.now())


@lru_cache
def get_engine():
    return create_engine(get_settings().database_url, pool_pre_ping=True)


def new_session() -> Session:
    return Session(get_engine())
