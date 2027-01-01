"""import tables: bank_formats, imports, category_rules; transactions.import_id/dedupe_hash

Statement import (M2). A frozen snapshot: it must NOT import app.models.

Revision ID: 0005
Revises: 0004
Create Date: 2027-01-01
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0005"
down_revision: str | None = "0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_FILE_TYPES = "file_type IN ('csv', 'xlsx', 'xls', 'pdf')"


def _timestamps() -> list[sa.Column]:
    return [
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
    ]


def upgrade() -> None:
    op.create_table(
        "bank_formats",
        sa.Column("id", sa.Integer(), sa.Identity(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("file_type", sa.String(10), nullable=False),
        sa.Column("header_signature", sa.String(64), nullable=False),
        sa.Column("column_mapping", postgresql.JSONB(), nullable=False),
        *_timestamps(),
        sa.PrimaryKeyConstraint("id", name="pk_bank_formats"),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name="fk_bank_formats_user_id_users", ondelete="CASCADE"
        ),
        sa.UniqueConstraint("user_id", "header_signature", name="uq_bank_formats_user_signature"),
        sa.CheckConstraint(_FILE_TYPES, name=op.f("ck_bank_formats_file_type_valid")),
    )

    op.create_table(
        "imports",
        sa.Column("id", sa.Integer(), sa.Identity(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("account_id", sa.Integer(), nullable=False),
        sa.Column("bank_format_id", sa.Integer(), nullable=True),
        sa.Column("filename", sa.String(255), nullable=False),
        sa.Column("file_type", sa.String(10), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("rows_in_file", sa.Integer(), nullable=False),
        sa.Column("rows_added", sa.Integer(), nullable=False),
        sa.Column("rows_duplicate", sa.Integer(), nullable=False),
        sa.Column("rows_skipped", sa.Integer(), nullable=False),
        sa.Column("date_from", sa.Date(), nullable=True),
        sa.Column("date_to", sa.Date(), nullable=True),
        *_timestamps(),
        sa.PrimaryKeyConstraint("id", name="pk_imports"),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name="fk_imports_user_id_users", ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["account_id"], ["accounts.id"], name="fk_imports_account_id_accounts"
        ),
        sa.ForeignKeyConstraint(
            ["bank_format_id"],
            ["bank_formats.id"],
            name="fk_imports_bank_format_id_bank_formats",
            ondelete="SET NULL",
        ),
        sa.CheckConstraint(_FILE_TYPES, name=op.f("ck_imports_file_type_valid")),
        sa.CheckConstraint(
            "status IN ('completed', 'undone')", name=op.f("ck_imports_status_valid")
        ),
        sa.CheckConstraint(
            "rows_in_file >= 0 AND rows_added >= 0 AND rows_duplicate >= 0 AND rows_skipped >= 0",
            name=op.f("ck_imports_row_counts_not_negative"),
        ),
    )
    op.create_index("ix_imports_user_created", "imports", ["user_id", "created_at"])

    op.create_table(
        "category_rules",
        sa.Column("id", sa.Integer(), sa.Identity(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=True),
        sa.Column("pattern", sa.String(100), nullable=False),
        sa.Column("match_type", sa.String(20), nullable=False),
        sa.Column("category_id", sa.Integer(), nullable=False),
        sa.Column("learned_from", sa.String(20), nullable=False),
        *_timestamps(),
        sa.PrimaryKeyConstraint("id", name="pk_category_rules"),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name="fk_category_rules_user_id_users", ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["category_id"], ["categories.id"], name="fk_category_rules_category_id_categories"
        ),
        sa.UniqueConstraint(
            "user_id",
            "pattern",
            "match_type",
            name="uq_category_rules_user_pattern",
            postgresql_nulls_not_distinct=True,
        ),
        sa.CheckConstraint(
            "match_type IN ('contains', 'exact')", name=op.f("ck_category_rules_match_type_valid")
        ),
        sa.CheckConstraint(
            "learned_from IN ('seed', 'manual', 'correction')",
            name=op.f("ck_category_rules_learned_from_valid"),
        ),
        sa.CheckConstraint(
            "pattern = upper(pattern) AND char_length(pattern) >= 2",
            name=op.f("ck_category_rules_pattern_upper"),
        ),
    )
    op.create_index("ix_category_rules_user_id", "category_rules", ["user_id"])

    op.add_column("transactions", sa.Column("import_id", sa.Integer(), nullable=True))
    op.add_column("transactions", sa.Column("dedupe_hash", sa.String(64), nullable=True))
    op.create_foreign_key(
        "fk_transactions_import_id_imports", "transactions", "imports", ["import_id"], ["id"]
    )
    op.create_index("ix_transactions_import_id", "transactions", ["import_id"])
    op.create_unique_constraint(
        "uq_transactions_user_dedupe_hash", "transactions", ["user_id", "dedupe_hash"]
    )
    op.create_check_constraint(
        op.f("ck_transactions_import_fields_together"),
        "transactions",
        "(import_id IS NULL) = (dedupe_hash IS NULL)",
    )


def downgrade() -> None:
    op.drop_constraint(op.f("ck_transactions_import_fields_together"), "transactions")
    op.drop_constraint("uq_transactions_user_dedupe_hash", "transactions")
    op.drop_index("ix_transactions_import_id", "transactions")
    op.drop_constraint("fk_transactions_import_id_imports", "transactions", type_="foreignkey")
    op.drop_column("transactions", "dedupe_hash")
    op.drop_column("transactions", "import_id")
    op.drop_index("ix_category_rules_user_id", "category_rules")
    op.drop_table("category_rules")
    op.drop_index("ix_imports_user_created", "imports")
    op.drop_table("imports")
    op.drop_table("bank_formats")
