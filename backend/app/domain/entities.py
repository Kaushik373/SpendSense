"""Plain, immutable data objects passed between repositories, services and the API.

They are deliberately NOT the SQLAlchemy models: a service working with these never touches
the database by accident (no lazy loading, no sessions), and tests can build them by hand.
"""

import datetime as dt
from dataclasses import dataclass

from app.domain.enums import AccountType, CategoryKind, PaymentMethod, TransactionSource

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
