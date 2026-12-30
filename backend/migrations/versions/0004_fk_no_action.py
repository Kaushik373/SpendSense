"""foreign keys: RESTRICT -> NO ACTION

0002 used ON DELETE RESTRICT for transactions -> accounts/categories and for a category's
parent. RESTRICT is checked immediately, row by row, so deleting a user (which cascades to
both accounts and transactions) could fail depending on the order Postgres processes them.
NO ACTION (the SQL default) gives the same protection for direct deletes but checks at the
end of the statement, after all cascades have run.

Applied migrations are never edited, so the fix is this new migration.

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-30
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0004"
down_revision: str | None = "0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# (table, column, referred table, constraint name)
_FOREIGN_KEYS = [
    ("transactions", "account_id", "accounts", "fk_transactions_account_id_accounts"),
    ("transactions", "category_id", "categories", "fk_transactions_category_id_categories"),
    ("categories", "parent_id", "categories", "fk_categories_parent_id_categories"),
]


def _recreate(ondelete: str | None) -> None:
    for table, column, referred, name in _FOREIGN_KEYS:
        op.drop_constraint(name, table, type_="foreignkey")
        op.create_foreign_key(name, table, referred, [column], ["id"], ondelete=ondelete)


def upgrade() -> None:
    _recreate(ondelete=None)  # None = default NO ACTION


def downgrade() -> None:
    _recreate(ondelete="RESTRICT")
