"""One statement upload: the import history row. Its transactions point back to it
(transactions.import_id), which is what makes "undo this import" possible.

Named StatementImport in Python because `import` is a keyword; the table is `imports`.
"""

import datetime as dt

from sqlalchemy import CheckConstraint, Date, ForeignKey, Identity, Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.domain.enums import FileType, ImportStatus
from app.models.base import Base, TimestampMixin, sql_in


class StatementImport(TimestampMixin, Base):
    __tablename__ = "imports"
    __table_args__ = (
        CheckConstraint(f"file_type {sql_in(FileType)}", name="file_type_valid"),
        CheckConstraint(f"status {sql_in(ImportStatus)}", name="status_valid"),
        CheckConstraint(
            "rows_in_file >= 0 AND rows_added >= 0 AND rows_duplicate >= 0 AND rows_skipped >= 0",
            name="row_counts_not_negative",
        ),
        Index("ix_imports_user_created", "user_id", "created_at"),
    )

    id: Mapped[int] = mapped_column(Integer, Identity(), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    account_id: Mapped[int] = mapped_column(ForeignKey("accounts.id"))
    # SET NULL: forgetting a saved layout must not erase the history of what was imported.
    bank_format_id: Mapped[int | None] = mapped_column(
        ForeignKey("bank_formats.id", ondelete="SET NULL")
    )
    filename: Mapped[str] = mapped_column(String(255))  # long digit runs masked
    file_type: Mapped[str] = mapped_column(String(10))
    status: Mapped[str] = mapped_column(String(20))
    rows_in_file: Mapped[int] = mapped_column(Integer)
    rows_added: Mapped[int] = mapped_column(Integer)
    rows_duplicate: Mapped[int] = mapped_column(Integer)
    rows_skipped: Mapped[int] = mapped_column(Integer)
    date_from: Mapped[dt.date | None] = mapped_column(Date)
    date_to: Mapped[dt.date | None] = mapped_column(Date)
