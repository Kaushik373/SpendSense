"""default categories: the built-in Indian category tree

Inserts the default categories (user_id NULL = shared by every user). Two levels:
a parent ("Food & Dining") and its children ("Food delivery"). A child always has the same
kind as its parent.

Why "Investments" and "Credit card bill" are transfers, not expenses: the money is still
yours (it moved into a fund, or paid off card spends that were already counted). Counting them
as spending would double-count and make savings look worse than they are.

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-30
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0003"
down_revision: str | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# (parent name, kind, [child names]). Frozen here on purpose: later edits need a new migration.
DEFAULT_CATEGORIES: list[tuple[str, str, list[str]]] = [
    ("Food & Dining", "expense", ["Groceries", "Food delivery", "Restaurants & cafes"]),
    ("Transport", "expense", ["Fuel", "Cab & auto", "Public transport", "Parking & tolls"]),
    ("Housing", "expense", ["Rent", "Maintenance & repairs", "Household help"]),
    (
        "Bills & Utilities",
        "expense",
        ["Electricity", "Mobile recharge", "Internet & DTH", "Water & gas"],
    ),
    ("Shopping", "expense", ["Clothing", "Electronics", "Home & kitchen"]),
    ("Health", "expense", ["Medicines", "Doctor & tests", "Fitness"]),
    ("Entertainment", "expense", ["Movies & events", "Subscriptions"]),
    ("Education", "expense", ["Fees", "Books & courses"]),
    ("Travel", "expense", ["Flights & trains", "Hotels", "Holidays"]),
    ("Personal care", "expense", []),
    ("EMI & Loans", "expense", []),
    ("Insurance", "expense", []),
    ("Gifts & Donations", "expense", []),
    ("Fees & Charges", "expense", []),
    ("Miscellaneous", "expense", []),
    (
        "Income",
        "income",
        ["Salary", "Freelance", "Interest", "Refunds & cashback", "Gifts received", "Other income"],
    ),
    ("Investments", "transfer", ["SIP & mutual funds", "Stocks", "FD & RD"]),
    (
        "Transfers",
        "transfer",
        ["Self transfer", "Credit card bill", "ATM withdrawal", "Wallet top-up"],
    ),
]

_INSERT_PARENT = sa.text("INSERT INTO categories (name, kind) VALUES (:name, :kind)")

# Children find their parent's id with a sub-select, so we never hard-code ids.
_INSERT_CHILD = sa.text(
    "INSERT INTO categories (name, kind, parent_id) "
    "SELECT :name, :kind, id FROM categories "
    "WHERE name = :parent AND user_id IS NULL AND parent_id IS NULL"
)


def upgrade() -> None:
    for parent, kind, children in DEFAULT_CATEGORIES:
        op.execute(_INSERT_PARENT.bindparams(name=parent, kind=kind))
        for child in children:
            op.execute(_INSERT_CHILD.bindparams(name=child, kind=kind, parent=parent))


def downgrade() -> None:
    # Children first: a parent cannot be deleted while children point at it (RESTRICT).
    # Fails on purpose if any transaction still uses a default category.
    op.execute("DELETE FROM categories WHERE user_id IS NULL AND parent_id IS NOT NULL")
    op.execute("DELETE FROM categories WHERE user_id IS NULL")
