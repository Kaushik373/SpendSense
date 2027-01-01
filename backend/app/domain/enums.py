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


# ---------------------------------------------------------------- statement import (M2)


class FileType(StrEnum):
    CSV = "csv"
    XLSX = "xlsx"  # modern Excel
    XLS = "xls"  # old Excel (still what many Indian banks export)
    PDF = "pdf"


class ImportStatus(StrEnum):
    COMPLETED = "completed"
    UNDONE = "undone"  # its transactions were deleted; the history row stays as a record


class AmountMode(StrEnum):
    """How a statement shows which way money moved."""

    DEBIT_CREDIT = "debit_credit"  # two columns: Withdrawal | Deposit
    SIGNED = "signed"  # one column: -500.00 / 500.00 (or "500.00 Dr")
    AMOUNT_AND_TYPE = "amount_and_type"  # one amount column + a "Dr/Cr" column


class RowStatus(StrEnum):
    """What the import will do with one statement row."""

    NEW = "new"  # will be added
    DUPLICATE = "duplicate"  # already imported before: skipped
    POSSIBLE_DUPLICATE = "possible_duplicate"  # looks like one you typed in by hand
    ERROR = "error"  # could not be read: skipped, with a reason


class MatchType(StrEnum):
    CONTAINS = "contains"  # the words appear anywhere in the description
    EXACT = "exact"  # the whole description is exactly this


class RuleSource(StrEnum):
    SEED = "seed"  # built-in rule shipped with the app
    MANUAL = "manual"  # you added it on the Rules page
    CORRECTION = "correction"  # learned from your corrections (M7)
