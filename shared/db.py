"""Database table mapping (like a JPA entity) and session setup."""

from datetime import date, datetime
from functools import lru_cache

from sqlalchemy import ForeignKey, Text, create_engine, func
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, relationship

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

    # Empty until the AI step has run for this release
    analysis: Mapped["ReleaseAnalysis | None"] = relationship()


class ReleaseAnalysis(Base):
    __tablename__ = "analyses"

    release_id: Mapped[int] = mapped_column(ForeignKey("releases.id"), primary_key=True)
    summary: Mapped[str]
    companies: Mapped[list[str]] = mapped_column(ARRAY(Text))
    topic: Mapped[str]
    severity: Mapped[str]
    model: Mapped[str]
    prompt_version: Mapped[int]
    body_md5: Mapped[str]
    analyzed_at: Mapped[datetime] = mapped_column(server_default=func.now())


@lru_cache
def get_engine():
    return create_engine(get_settings().database_url, pool_pre_ping=True)


def new_session() -> Session:
    return Session(get_engine())
