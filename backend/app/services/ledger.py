"""Ledger service: the business rules for adding, editing, deleting and listing transactions.

It knows nothing about HTTP or SQL. It receives its repositories and clock through the
constructor (Dependency Injection), so tests run it against in-memory fakes with a fixed date.
The same service will later be called by the MCP tools (M4) and the import pipeline (M2).
"""

import dataclasses
import datetime as dt
from dataclasses import dataclass
from decimal import Decimal

from app.domain.entities import (
    Category,
    Transaction,
    TransactionData,
    TransactionFilters,
    TransactionPage,
)
from app.domain.enums import CategoryKind, Direction, PaymentMethod, TransactionSource
from app.domain.errors import InvalidInputError, NotFoundError
from app.domain.repositories import (
    AccountRepository,
    CategoryRepository,
    TransactionRepository,
)
from app.services.clock import DateClock
from app.services.money import InvalidAmountError, parse_rupees

MAX_DESCRIPTION_LENGTH = 500
MAX_NOTE_LENGTH = 2000
DEFAULT_PAGE_SIZE = 50
MAX_PAGE_SIZE = 100


@dataclass(frozen=True)
class TransactionInput:
    """What a person enters: a positive amount plus a direction (money out or in)."""

    account_id: int
    category_id: int | None
    date: dt.date
    amount: str | Decimal  # rupees, e.g. "250.50"; never negative
    direction: Direction
    description: str
    payment_method: PaymentMethod
    note: str | None = None


@dataclass(frozen=True)
class TransactionQuery:
    """List filters as the user gives them. category_id may be a parent category."""

    date_from: dt.date | None = None
    date_to: dt.date | None = None
    account_id: int | None = None
    category_id: int | None = None
    search: str | None = None


class LedgerService:
    def __init__(
        self,
        transactions: TransactionRepository,
        accounts: AccountRepository,
        categories: CategoryRepository,
        today: DateClock,
    ) -> None:
        self._transactions = transactions
        self._accounts = accounts
        self._categories = categories
        self._today = today

    # ------------------------------------------------------------------ commands

    async def add_transaction(
        self,
        user_id: int,
        data: TransactionInput,
        *,
        source: TransactionSource = TransactionSource.MANUAL,
    ) -> Transaction:
        record = await self._validate(user_id, data, source=source, existing=None)
        return await self._transactions.add(user_id, record)

    async def update_transaction(
        self, user_id: int, transaction_id: int, data: TransactionInput
    ) -> Transaction:
        existing = await self.get_transaction(user_id, transaction_id)
        # The source records where a row came from, so an edit never changes it.
        record = await self._validate(user_id, data, source=existing.source, existing=existing)
        updated = await self._transactions.update(user_id, transaction_id, record)
        if updated is None:  # deleted between our read and our write
            raise NotFoundError("Transaction not found")
        return updated

    async def delete_transaction(self, user_id: int, transaction_id: int) -> None:
        if not await self._transactions.delete(user_id, transaction_id):
            raise NotFoundError("Transaction not found")

    # ------------------------------------------------------------------- queries

    async def get_transaction(self, user_id: int, transaction_id: int) -> Transaction:
        transaction = await self._transactions.get(user_id, transaction_id)
        if transaction is None:
            raise NotFoundError("Transaction not found")
        return transaction

    async def list_transactions(
        self,
        user_id: int,
        query: TransactionQuery,
        *,
        page: int = 1,
        page_size: int = DEFAULT_PAGE_SIZE,
    ) -> TransactionPage:
        if page < 1:
            raise InvalidInputError("page", "Page must be 1 or more")
        if not 1 <= page_size <= MAX_PAGE_SIZE:
            raise InvalidInputError("page_size", f"Page size must be 1 to {MAX_PAGE_SIZE}")
        if query.date_from and query.date_to and query.date_from > query.date_to:
            raise InvalidInputError("date_from", "Start date is after end date")

        category_ids = None
        if query.category_id is not None:
            category_ids = _with_children(
                query.category_id, await self._categories.list_visible(user_id)
            )

        filters = TransactionFilters(
            date_from=query.date_from,
            date_to=query.date_to,
            account_id=query.account_id,
            category_ids=category_ids,
            search=(query.search or "").strip() or None,
        )
        result = await self._transactions.list(
            user_id, filters, limit=page_size, offset=(page - 1) * page_size
        )
        return dataclasses.replace(result, page=page, page_size=page_size)

    # ---------------------------------------------------------------- validation

    async def _validate(
        self,
        user_id: int,
        data: TransactionInput,
        *,
        source: TransactionSource,
        existing: Transaction | None,
    ) -> TransactionData:
        """Check every business rule and return a clean record with a signed amount."""
        description = data.description.strip()
        if not description:
            raise InvalidInputError("description", "Description is required")
        if len(description) > MAX_DESCRIPTION_LENGTH:
            raise InvalidInputError(
                "description", f"Description is longer than {MAX_DESCRIPTION_LENGTH} characters"
            )

        note = (data.note or "").strip() or None
        if note is not None and len(note) > MAX_NOTE_LENGTH:
            raise InvalidInputError("note", f"Note is longer than {MAX_NOTE_LENGTH} characters")

        try:
            paise = parse_rupees(data.amount)
        except InvalidAmountError as exc:
            raise InvalidInputError("amount", exc.args[0]) from exc
        if paise <= 0:
            raise InvalidInputError(
                "amount", "Amount must be more than zero (choose spent or received instead)"
            )

        if data.date > self._today():
            raise InvalidInputError("date", "Date cannot be in the future")

        account = await self._accounts.get(user_id, data.account_id)
        if account is None:
            raise InvalidInputError("account_id", "Account not found")
        # Archived accounts take no new transactions, but old ones on them stay editable.
        keeps_same_account = existing is not None and existing.account_id == account.id
        if account.archived and not keeps_same_account:
            raise InvalidInputError("account_id", "This account is archived")

        if data.category_id is not None:
            categories = await self._categories.list_visible(user_id)
            category = next((c for c in categories if c.id == data.category_id), None)
            if category is None:
                raise InvalidInputError("category_id", "Category not found")
            _check_direction_matches(category, data.direction)

        signed = -paise if data.direction is Direction.OUT else paise
        return TransactionData(
            account_id=account.id,
            category_id=data.category_id,
            date=data.date,
            amount_paise=signed,
            description=description,
            payment_method=data.payment_method,
            note=note,
            source=source,
        )


def _check_direction_matches(category: Category, direction: Direction) -> None:
    """Expense categories are for money out, income categories for money in.
    Transfers (e.g. ATM withdrawal, self transfer) can go either way."""
    if category.kind is CategoryKind.EXPENSE and direction is Direction.IN:
        raise InvalidInputError(
            "category_id", f"'{category.name}' is an expense category; choose 'spent'"
        )
    if category.kind is CategoryKind.INCOME and direction is Direction.OUT:
        raise InvalidInputError(
            "category_id", f"'{category.name}' is an income category; choose 'received'"
        )


def _with_children(category_id: int, categories: list[Category]) -> frozenset[int]:
    """A category plus its direct children (the tree is two levels deep)."""
    children = {c.id for c in categories if c.parent_id == category_id}
    return frozenset({category_id, *children})
