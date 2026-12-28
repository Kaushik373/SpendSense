"""enable pgvector

Turns on the pgvector extension, which adds the `vector` column type and similarity operators
to Postgres. Must run before any table can have an embedding column (merchants, memories).

Revision ID: 0001
Revises:
Create Date: 2026-12-28 17:52:17.211980
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0001"
down_revision: str | None = None  # first migration: nothing comes before it
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")


def downgrade() -> None:
    op.execute("DROP EXTENSION IF EXISTS vector")
