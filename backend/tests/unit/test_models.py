"""Checks on the table definitions that need no database."""

from sqlalchemy import CheckConstraint

from app.domain.enums import AccountType
from app.models import Base
from app.models.base import sql_in


def test_all_tables_registered() -> None:
    assert set(Base.metadata.tables) == {
        "users",
        "accounts",
        "categories",
        "transactions",
        "bank_formats",
        "imports",
        "category_rules",
    }


def test_check_constraint_names_follow_convention() -> None:
    # Every CHECK must be named "ck_<table>_<name>" exactly once (no doubled prefix),
    # because migrations refer to constraints by these names.
    for table in Base.metadata.sorted_tables:
        for constraint in table.constraints:
            if isinstance(constraint, CheckConstraint):
                name = str(constraint.name)
                assert name.startswith(f"ck_{table.name}_")
                assert name.count("ck_") == 1, name


def test_money_column_is_bigint() -> None:
    column = Base.metadata.tables["transactions"].c.amount_paise
    assert column.type.__class__.__name__ == "BigInteger"
    assert column.nullable is False


def test_sql_in_renders_enum_values() -> None:
    assert sql_in(AccountType) == "IN ('bank', 'card', 'cash', 'wallet')"
