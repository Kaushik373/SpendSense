"""One money movement. The heart of the ledger.

amount_paise is signed: negative = money out (spend), positive = money in (income).
import_id / dedupe_hash are set only for rows that came from a statement upload (M2).
merchant_id arrives in M7 with the merchants table.
"""

import datetime as dt

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    Date,
    ForeignKey,
    Identity,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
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
        Index("ix_transactions_import_id", "import_id"),  # "undo import" finds its rows fast
        # The duplicate guard: the same statement row can never be stored twice for a user,
        # even if two uploads race. NULLs (hand-entered rows) never clash with each other.
        UniqueConstraint("user_id", "dedupe_hash", name="uq_transactions_user_dedupe_hash"),
        CheckConstraint(
            "(import_id IS NULL) = (dedupe_hash IS NULL)", name="import_fields_together"
        ),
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
    # Imported rows only. Default ON DELETE (NO ACTION): undoing an import deletes its rows first.
    import_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("imports.id"))
    # SHA-256 of (account, date, amount, reference or description, nth occurrence): see
    # app/importers/dedupe.py. Computed from the raw text BEFORE masking.
    dedupe_hash: Mapped[str | None] = mapped_column(String(64))
