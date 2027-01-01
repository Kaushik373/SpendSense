"""SQLAlchemy models (database tables).

Importing this package registers every model on `Base.metadata`, which Alembic reads to
compare the models with the real database.
"""

from app.models.account import Account
from app.models.bank_format import BankFormat
from app.models.base import Base
from app.models.category import Category
from app.models.category_rule import CategoryRule
from app.models.statement_import import StatementImport
from app.models.transaction import Transaction
from app.models.user import User

__all__ = [
    "Account",
    "BankFormat",
    "Base",
    "Category",
    "CategoryRule",
    "StatementImport",
    "Transaction",
    "User",
]
