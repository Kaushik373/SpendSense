"""Fixed lists of allowed values, shared by models, schemas and services.

Plain Python (no SQLAlchemy), so the domain layer can use them. Stored in Postgres as
plain text guarded by CHECK constraints (not Postgres ENUM types),
because adding a value to a Postgres ENUM later needs awkward migrations, while changing a
CHECK constraint is a one-line migration.
"""

from enum import StrEnum


class AccountType(StrEnum):
    BANK = "bank"
    CARD = "card"
    CASH = "cash"
    WALLET = "wallet"


class CategoryKind(StrEnum):
    EXPENSE = "expense"
    INCOME = "income"
    TRANSFER = "transfer"  # moving your own money (e.g. bank -> wallet): neither spend nor income


class PaymentMethod(StrEnum):
    UPI = "upi"
    CARD = "card"
    CASH = "cash"
    NETBANKING = "netbanking"
    OTHER = "other"


class TransactionSource(StrEnum):
    MANUAL = "manual"  # typed into the form
    CHAT = "chat"  # quick add from the chat agent (M6)
    IMPORT = "import"  # bank statement upload (M2)


class Direction(StrEnum):
    """Which way money moved, as chosen in the form. Decides the sign of amount_paise."""

    OUT = "out"  # spend: stored negative
    IN = "in"  # income: stored positive
