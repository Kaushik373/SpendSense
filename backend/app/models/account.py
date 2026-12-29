"""A place money lives: a bank account, credit card, cash wallet or UPI/e-wallet."""

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    ForeignKey,
    Identity,
    Integer,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin
from app.models.enums import AccountType, sql_in


class Account(TimestampMixin, Base):
    __tablename__ = "accounts"
    __table_args__ = (
        CheckConstraint(f"type {sql_in(AccountType)}", name="type_valid"),
        # Only the last 4 digits are ever stored (CLAUDE.md: mask account numbers).
        CheckConstraint("last4 ~ '^[0-9]{4}$'", name="last4_four_digits"),
        UniqueConstraint("user_id", "name", name="uq_accounts_user_name"),
    )

    id: Mapped[int] = mapped_column(Integer, Identity(), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(100))  # e.g. "HDFC Savings"
    type: Mapped[str] = mapped_column(String(20))
    bank_name: Mapped[str | None] = mapped_column(String(100))
    last4: Mapped[str | None] = mapped_column(String(4))
    # Accounts with transactions are archived, not deleted, so history stays intact.
    archived: Mapped[bool] = mapped_column(Boolean, server_default="false")
