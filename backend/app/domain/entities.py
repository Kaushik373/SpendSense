"""Plain, immutable data objects passed between repositories, services and the API.

They are deliberately NOT the SQLAlchemy models: a service working with these never touches
the database by accident (no lazy loading, no sessions), and tests can build them by hand.
"""

import datetime as dt
from dataclasses import dataclass

from app.domain.enums import (
    AccountType,
    AmountMode,
    CategoryKind,
    FileType,
    ImportStatus,
    MatchType,
    PaymentMethod,
    RuleSource,
    TransactionSource,
)

# ----------------------------------------------------------------------------- users


@dataclass(frozen=True)
class User:
    id: int
    email: str
    password_hash: str


# -------------------------------------------------------------------------- accounts


@dataclass(frozen=True)
class AccountData:
    """The editable fields of an account (used for create and update)."""

    name: str
    type: AccountType
    bank_name: str | None = None
    last4: str | None = None
    archived: bool = False


@dataclass(frozen=True)
class Account:
    id: int
    name: str
    type: AccountType
    bank_name: str | None
    last4: str | None
    archived: bool


# ------------------------------------------------------------------------ categories


@dataclass(frozen=True)
class Category:
    id: int
    name: str
    kind: CategoryKind
    parent_id: int | None
    is_default: bool  # True = built-in (user_id NULL)


# ---------------------------------------------------------------------- transactions


@dataclass(frozen=True)
class TransactionData:
    """Validated fields of a transaction, ready to store. amount_paise is already signed."""

    account_id: int
    category_id: int | None
    date: dt.date
    amount_paise: int
    description: str
    payment_method: PaymentMethod
    note: str | None
    source: TransactionSource


@dataclass(frozen=True)
class Transaction:
    id: int
    account_id: int
    category_id: int | None
    date: dt.date
    amount_paise: int
    description: str
    payment_method: PaymentMethod
    note: str | None
    source: TransactionSource
    created_at: dt.datetime
    updated_at: dt.datetime


@dataclass(frozen=True)
class TransactionFilters:
    """What the list page can filter by. None = no filter on that field."""

    date_from: dt.date | None = None
    date_to: dt.date | None = None
    account_id: int | None = None
    # A set, because filtering by a parent category also matches its children.
    category_ids: frozenset[int] | None = None
    search: str | None = None


@dataclass(frozen=True)
class TransactionPage:
    """One page of results plus totals over ALL matching rows (not just this page)."""

    items: list[Transaction]
    total_count: int
    total_out_paise: int  # money out, as a positive number
    total_in_paise: int
    page: int = 1
    page_size: int = 50


# ------------------------------------------------------------------ statement import (M2)


@dataclass(frozen=True)
class ColumnMapping:
    """Which column (0-based position in the header row) holds what, for one statement layout.

    Confirmed by the user once per bank layout and saved, so the next statement from the same
    bank imports without asking again.
    """

    date: int
    description: tuple[int, ...]  # some banks split the narration over two columns
    amount_mode: AmountMode
    debit: int | None = None  # DEBIT_CREDIT
    credit: int | None = None  # DEBIT_CREDIT
    amount: int | None = None  # SIGNED and AMOUNT_AND_TYPE
    type_column: int | None = None  # AMOUNT_AND_TYPE: the "Dr/Cr" column
    negative_is_debit: bool = True  # SIGNED: False for card statements where spends are positive
    reference: int | None = None  # cheque / UTR / ref no: makes duplicate detection sharper
    date_format: str | None = None  # e.g. "%d/%m/%Y"; None = detect from the values


@dataclass(frozen=True)
class BankFormat:
    """A saved statement layout: its header fingerprint and the confirmed column mapping."""

    id: int
    name: str
    file_type: FileType
    header_signature: str
    mapping: ColumnMapping


@dataclass(frozen=True)
class ImportedTransaction:
    """One statement row ready to store: the ledger fields plus its duplicate fingerprint."""

    data: TransactionData
    dedupe_hash: str


@dataclass(frozen=True)
class NewImport:
    """The history record of one upload, before it is saved."""

    account_id: int
    filename: str
    file_type: FileType
    bank_format_id: int | None
    rows_in_file: int
    rows_duplicate: int
    rows_skipped: int
    date_from: dt.date | None
    date_to: dt.date | None


@dataclass(frozen=True)
class ImportRecord:
    id: int
    account_id: int
    filename: str
    file_type: FileType
    bank_format_id: int | None
    status: ImportStatus
    rows_in_file: int
    rows_added: int
    rows_duplicate: int
    rows_skipped: int
    date_from: dt.date | None
    date_to: dt.date | None
    created_at: dt.datetime


# ------------------------------------------------------------------------ category rules


@dataclass(frozen=True)
class CategoryRuleData:
    pattern: str  # stored in UPPER CASE
    match_type: MatchType
    category_id: int


@dataclass(frozen=True)
class CategoryRule:
    id: int
    pattern: str
    match_type: MatchType
    category_id: int
    source: RuleSource
    is_default: bool  # True = built-in (user_id NULL), read-only
