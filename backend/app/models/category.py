"""Spending/income categories, two levels deep (e.g. "Food & Dining" > "Food delivery").

user_id NULL = a built-in default category shared by everyone; a user_id = one the user made.
"""

from sqlalchemy import CheckConstraint, ForeignKey, Identity, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.domain.enums import CategoryKind
from app.models.base import Base, TimestampMixin, sql_in


class Category(TimestampMixin, Base):
    __tablename__ = "categories"
    __table_args__ = (
        CheckConstraint(f"kind {sql_in(CategoryKind)}", name="kind_valid"),
        CheckConstraint("parent_id IS NULL OR parent_id <> id", name="not_own_parent"),
        # No two siblings with the same name. NULLS NOT DISTINCT (Postgres 15+) makes two
        # NULL user_ids / parent_ids count as equal, so defaults can't be duplicated either.
        UniqueConstraint(
            "user_id",
            "parent_id",
            "name",
            name="uq_categories_user_parent_name",
            postgresql_nulls_not_distinct=True,
        ),
    )

    id: Mapped[int] = mapped_column(Integer, Identity(), primary_key=True)
    user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    name: Mapped[str] = mapped_column(String(100))
    # Default ON DELETE (NO ACTION): a parent with children cannot be deleted by accident,
    # but deleting the user still cascades cleanly (the check runs at the end of the statement).
    parent_id: Mapped[int | None] = mapped_column(ForeignKey("categories.id"), index=True)
    kind: Mapped[str] = mapped_column(String(20))
