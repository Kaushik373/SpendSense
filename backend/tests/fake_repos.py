"""In-memory repositories: the same interfaces as the Postgres ones, backed by Python dicts.

Services cannot tell the difference, which is the whole point of the Repository pattern:
unit tests run in milliseconds with no database. The Postgres versions are tested separately
against a real database (tests/integration).
"""

import dataclasses
import datetime as dt
import itertools

from app.domain.entities import (
    Account,
    AccountData,
    Category,
    Transaction,
    TransactionData,
    TransactionFilters,
    TransactionPage,
    User,
)
from app.domain.enums import CategoryKind
from app.domain.errors import ConflictError

FIXED_NOW = dt.datetime(2026, 12, 30, 6, 30, tzinfo=dt.UTC)


class FakeHasher:
    """Fast stand-in for Argon2 (which is slow on purpose). Same interface: PasswordHasher."""

    def hash(self, password: str) -> str:
        return f"hashed:{password}"

    def verify(self, password: str, password_hash: str) -> bool:
        return password_hash == f"hashed:{password}"


class InMemoryUserRepository:
    def __init__(self) -> None:
        self.users: dict[int, User] = {}
        self._ids = itertools.count(1)

    async def get_by_id(self, user_id: int) -> User | None:
        return self.users.get(user_id)

    async def get_by_email(self, email: str) -> User | None:
        return next((u for u in self.users.values() if u.email == email), None)

    async def add(self, email: str, password_hash: str) -> User:
        if await self.get_by_email(email):
            raise ConflictError("A user with this email already exists")
        user = User(id=next(self._ids), email=email, password_hash=password_hash)
        self.users[user.id] = user
        return user

    async def set_password_hash(self, user_id: int, password_hash: str) -> None:
        self.users[user_id] = dataclasses.replace(self.users[user_id], password_hash=password_hash)


class InMemoryAccountRepository:
    def __init__(self) -> None:
        self.rows: dict[int, tuple[int, Account]] = {}  # id -> (user_id, account)
        self._ids = itertools.count(1)

    async def list(self, user_id: int, *, include_archived: bool) -> list[Account]:
        return [
            a
            for owner, a in self.rows.values()
            if owner == user_id and (include_archived or not a.archived)
        ]

    async def get(self, user_id: int, account_id: int) -> Account | None:
        owner, account = self.rows.get(account_id, (None, None))
        return account if owner == user_id else None

    async def add(self, user_id: int, data: AccountData) -> Account:
        self._check_name_free(user_id, data.name, except_id=None)
        account = Account(id=next(self._ids), **dataclasses.asdict(data))
        self.rows[account.id] = (user_id, account)
        return account

    async def update(self, user_id: int, account_id: int, data: AccountData) -> Account | None:
        if await self.get(user_id, account_id) is None:
            return None
        self._check_name_free(user_id, data.name, except_id=account_id)
        account = Account(id=account_id, **dataclasses.asdict(data))
        self.rows[account_id] = (user_id, account)
        return account

    def _check_name_free(self, user_id: int, name: str, except_id: int | None) -> None:
        for owner, a in self.rows.values():
            if owner == user_id and a.name == name and a.id != except_id:
                raise ConflictError("An account with this name already exists")


class InMemoryCategoryRepository:
    """Starts with a small default tree, like the one migration 0003 seeds."""

    def __init__(self) -> None:
        self.categories: list[Category] = [
            Category(1, "Food & Dining", CategoryKind.EXPENSE, None, True),
            Category(2, "Groceries", CategoryKind.EXPENSE, 1, True),
            Category(3, "Food delivery", CategoryKind.EXPENSE, 1, True),
            Category(4, "Income", CategoryKind.INCOME, None, True),
            Category(5, "Salary", CategoryKind.INCOME, 4, True),
            Category(6, "Transfers", CategoryKind.TRANSFER, None, True),
            Category(7, "ATM withdrawal", CategoryKind.TRANSFER, 6, True),
        ]

    async def list_visible(self, user_id: int) -> list[Category]:
        return list(self.categories)


class InMemoryTransactionRepository:
    def __init__(self) -> None:
        self.rows: dict[int, tuple[int, Transaction]] = {}
        self._ids = itertools.count(1)

    async def add(self, user_id: int, data: TransactionData) -> Transaction:
        transaction = _build(next(self._ids), data, created_at=FIXED_NOW)
        self.rows[transaction.id] = (user_id, transaction)
        return transaction

    async def get(self, user_id: int, transaction_id: int) -> Transaction | None:
        owner, transaction = self.rows.get(transaction_id, (None, None))
        return transaction if owner == user_id else None

    async def update(
        self, user_id: int, transaction_id: int, data: TransactionData
    ) -> Transaction | None:
        existing = await self.get(user_id, transaction_id)
        if existing is None:
            return None
        transaction = _build(transaction_id, data, created_at=existing.created_at)
        self.rows[transaction_id] = (user_id, transaction)
        return transaction

    async def delete(self, user_id: int, transaction_id: int) -> bool:
        if await self.get(user_id, transaction_id) is None:
            return False
        del self.rows[transaction_id]
        return True

    async def list(
        self, user_id: int, filters: TransactionFilters, *, limit: int, offset: int
    ) -> TransactionPage:
        matching = [
            t for owner, t in self.rows.values() if owner == user_id and _matches(t, filters)
        ]
        matching.sort(key=lambda t: (t.date, t.id), reverse=True)
        return TransactionPage(
            items=matching[offset : offset + limit],
            total_count=len(matching),
            total_out_paise=-sum(t.amount_paise for t in matching if t.amount_paise < 0),
            total_in_paise=sum(t.amount_paise for t in matching if t.amount_paise > 0),
        )


def _build(id_: int, data: TransactionData, *, created_at: dt.datetime) -> Transaction:
    return Transaction(
        id=id_, created_at=created_at, updated_at=FIXED_NOW, **dataclasses.asdict(data)
    )


def _matches(t: Transaction, f: TransactionFilters) -> bool:
    if f.date_from and t.date < f.date_from:
        return False
    if f.date_to and t.date > f.date_to:
        return False
    if f.account_id is not None and t.account_id != f.account_id:
        return False
    if f.category_ids is not None and t.category_id not in f.category_ids:
        return False
    if f.search:
        haystack = f"{t.description} {t.note or ''}".lower()
        if f.search.lower() not in haystack:
            return False
    return True
