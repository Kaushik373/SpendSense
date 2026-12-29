"""SQLAlchemy models (database tables).

Importing this package registers every model on `Base.metadata`, which Alembic reads to
compare the models with the real database.
"""

from app.models.account import Account
from app.models.base import Base
from app.models.category import Category
from app.models.transaction import Transaction
from app.models.user import User

__all__ = ["Account", "Base", "Category", "Transaction", "User"]
