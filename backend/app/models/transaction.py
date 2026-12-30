"""One money movement. The heart of the ledger.

amount_paise is signed: negative = money out (spend), positive = money in (income).
Columns for imports and merchants (import_id, merchant_id, dedupe_hash) arrive in M2/M7
as their own migrations, together with the tables they point to.
"""

import datetime as dt

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    Date,
    ForeignKey,
    Identity,
    Index,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.domain.enums import PaymentMethod, TransactionSource
from app.models.base import Base, TimestampMixin, sql_in


class Transaction(TimestampMixin, Base):
    __tablename__ = "transactions"
    __table_args__ = (
        CheckConstraint("amount_paise <> 0", name="amount_not_zero"),
        CheckConstraint(f"payment_method {sql_in(PaymentMethod)}", name="payment_method_valid"),
        CheckConstraint(f"source {sql_in(TransactionSource)}", name="source_valid"),
        # The list page asks "my transactions, newest first": this index answers it directly.
        Index("ix_transactions_user_date", "user_id", "date"),
        Index("ix_transactions_user_category", "user_id", "category_id"),
        Index("ix_transactions_user_account", "user_id", "account_id"),
    )

    # BIGINT: transactions are the one table that can grow large over years of imports.
    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    # Default ON DELETE (NO ACTION): an account or category that still has transactions
    # cannot be deleted. Unlike RESTRICT, the check waits until the end of the statement,
    # so deleting a user (which cascades to accounts AND transactions) still works.
    account_id: Mapped[int] = mapped_column(ForeignKey("accounts.id"))
    # NULL = "Uncategorised" (e.g. imported while the LLM was unavailable).
    category_id: Mapped[int | None] = mapped_column(ForeignKey("categories.id"))
    date: Mapped[dt.date] = mapped_column(Date)  # the day it happened, in IST; no time part needed
    amount_paise: Mapped[int] = mapped_column(BigInteger)
    description_raw: Mapped[str] = mapped_column(String(500))  # "Swiggy", "UPI/9876/ZOMATO"
    payment_method: Mapped[str] = mapped_column(String(20))
    note: Mapped[str | None] = mapped_column(Text)
    source: Mapped[str] = mapped_column(String(20))
