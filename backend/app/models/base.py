"""The declarative base every SQLAlchemy model inherits from, plus shared column helpers."""

from datetime import datetime
from enum import StrEnum

from sqlalchemy import DateTime, MetaData, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

# Give every constraint and index a predictable name. Without this, Postgres invents names
# like "transactions_check1", and later migrations cannot reliably find them to change or drop.
NAMING_CONVENTION = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=NAMING_CONVENTION)


class TimestampMixin:
    """Adds created_at / updated_at, filled in by the database itself (in UTC)."""

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


def sql_in(enum: type[StrEnum]) -> str:
    """Render "IN ('a', 'b')" for a CHECK constraint from an enum's values."""
    values = ", ".join(f"'{member.value}'" for member in enum)
    return f"IN ({values})"
