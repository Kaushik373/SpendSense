"""Category rules: "a description containing SWIGGY -> Food delivery".

user_id NULL = a built-in rule (seeded by migration 0006); otherwise the user's own rule.
A user's rules are checked before the built-in ones, so they can override them.
"""

from sqlalchemy import CheckConstraint, ForeignKey, Identity, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.domain.enums import MatchType, RuleSource
from app.models.base import Base, TimestampMixin, sql_in


class CategoryRule(TimestampMixin, Base):
    __tablename__ = "category_rules"
    __table_args__ = (
        CheckConstraint(f"match_type {sql_in(MatchType)}", name="match_type_valid"),
        CheckConstraint(f"learned_from {sql_in(RuleSource)}", name="learned_from_valid"),
        CheckConstraint(
            "pattern = upper(pattern) AND char_length(pattern) >= 2", name="pattern_upper"
        ),
        UniqueConstraint(
            "user_id",
            "pattern",
            "match_type",
            name="uq_category_rules_user_pattern",
            postgresql_nulls_not_distinct=True,
        ),
    )

    id: Mapped[int] = mapped_column(Integer, Identity(), primary_key=True)
    user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    pattern: Mapped[str] = mapped_column(String(100))
    match_type: Mapped[str] = mapped_column(String(20))
    category_id: Mapped[int] = mapped_column(ForeignKey("categories.id"))
    learned_from: Mapped[str] = mapped_column(String(20))
