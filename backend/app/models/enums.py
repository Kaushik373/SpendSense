"""Fixed lists of allowed values, shared by models, schemas and services.

Stored in Postgres as plain text guarded by CHECK constraints (not Postgres ENUM types),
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


def sql_in(enum: type[StrEnum]) -> str:
    """Render "IN ('a', 'b')" for a CHECK constraint from an enum's values."""
    values = ", ".join(f"'{member.value}'" for member in enum)
    return f"IN ({values})"
