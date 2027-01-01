"""A saved statement layout: which column is the date, the amount, ... for one bank's file.

header_signature is a fingerprint (SHA-256) of the file's header row, so the next statement
with the same headers is recognised and imported without asking again.
"""

from typing import Any

from sqlalchemy import CheckConstraint, ForeignKey, Identity, Integer, String, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.domain.enums import FileType
from app.models.base import Base, TimestampMixin, sql_in


class BankFormat(TimestampMixin, Base):
    __tablename__ = "bank_formats"
    __table_args__ = (
        CheckConstraint(f"file_type {sql_in(FileType)}", name="file_type_valid"),
        UniqueConstraint("user_id", "header_signature", name="uq_bank_formats_user_signature"),
    )

    id: Mapped[int] = mapped_column(Integer, Identity(), primary_key=True)
    # Per user: a layout is learned from that user's own files.
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    name: Mapped[str] = mapped_column(String(100))  # "HDFC savings CSV"
    file_type: Mapped[str] = mapped_column(String(10))
    header_signature: Mapped[str] = mapped_column(String(64))
    # JSONB: the mapping is always read and written as one piece, never queried inside.
    column_mapping: Mapped[dict[str, Any]] = mapped_column(JSONB)
