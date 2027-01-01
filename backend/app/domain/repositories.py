"""Repository interfaces (the Repository pattern).

A repository hides *how* data is stored behind a small set of methods. Services depend only
on these Protocols, so the storage can be swapped (Postgres in the app, an in-memory fake in
tests) without changing a line of service code.

`Protocol` = structural typing: any class with these methods fits, no inheritance needed.
Every method takes `user_id`, so one user can never read or change another user's data.
"""

import datetime as dt
from collections.abc import Collection
from typing import Protocol

from app.domain.entities import (
    Account,
    AccountData,
    BankFormat,
    Category,
    CategoryRule,
    CategoryRuleData,
    ColumnMapping,
    ImportedTransaction,
    ImportRecord,
    NewImport,
    Transaction,
    TransactionData,
    TransactionFilters,
    TransactionPage,
    User,
)
from app.domain.enums import FileType, RuleSource


class UserRepository(Protocol):
    async def get_by_id(self, user_id: int) -> User | None: ...

    async def get_by_email(self, email: str) -> User | None: ...

    async def add(self, email: str, password_hash: str) -> User:
        """Raises ConflictError if the email is taken."""
        ...

    async def set_password_hash(self, user_id: int, password_hash: str) -> None: ...


class AccountRepository(Protocol):
    async def list(self, user_id: int, *, include_archived: bool) -> list[Account]: ...

    async def get(self, user_id: int, account_id: int) -> Account | None: ...

    async def add(self, user_id: int, data: AccountData) -> Account:
        """Raises ConflictError if the name is taken."""
        ...

    async def update(self, user_id: int, account_id: int, data: AccountData) -> Account | None:
        """Returns None if not found. Raises ConflictError if the new name is taken."""
        ...


class CategoryRepository(Protocol):
    async def list_visible(self, user_id: int) -> list[Category]:
        """Default categories plus the user's own."""
        ...


class TransactionRepository(Protocol):
    async def add(self, user_id: int, data: TransactionData) -> Transaction: ...

    async def get(self, user_id: int, transaction_id: int) -> Transaction | None: ...

    async def update(
        self, user_id: int, transaction_id: int, data: TransactionData
    ) -> Transaction | None: ...

    async def delete(self, user_id: int, transaction_id: int) -> bool:
        """Returns False if there was nothing to delete."""
        ...

    async def existing_dedupe_hashes(self, user_id: int, hashes: Collection[str]) -> set[str]:
        """Which of these fingerprints are already in the ledger (i.e. imported before)."""
        ...

    async def non_imported_amounts(
        self, user_id: int, account_id: int, date_from: dt.date, date_to: dt.date
    ) -> list[tuple[dt.date, int]]:
        """(date, amount_paise) of every hand-entered (not imported) transaction on this
        account in the date range. Used to spot statement rows you already typed in."""
        ...

    async def list(
        self, user_id: int, filters: TransactionFilters, *, limit: int, offset: int
    ) -> TransactionPage:
        """Newest first. Totals cover every matching row, not just this page."""
        ...


class BankFormatRepository(Protocol):
    async def get_by_signature(self, user_id: int, header_signature: str) -> BankFormat | None: ...

    async def save(
        self,
        user_id: int,
        *,
        name: str,
        file_type: FileType,
        header_signature: str,
        mapping: ColumnMapping,
    ) -> BankFormat:
        """Insert, or replace the mapping of the format with the same signature."""
        ...


class ImportRepository(Protocol):
    async def save(
        self, user_id: int, data: NewImport, rows: list[ImportedTransaction]
    ) -> ImportRecord:
        """Store the history record and its transactions in ONE database transaction (all or
        nothing). Rows whose dedupe_hash already exists are skipped; rows_added is the
        number actually inserted."""
        ...

    async def list(self, user_id: int, *, limit: int) -> list[ImportRecord]:
        """Newest first."""
        ...

    async def get(self, user_id: int, import_id: int) -> ImportRecord | None: ...

    async def undo(self, user_id: int, import_id: int) -> ImportRecord | None:
        """Delete the import's transactions and mark it undone, atomically.
        Returns None if not found."""
        ...


class CategoryRuleRepository(Protocol):
    async def list_for_user(self, user_id: int) -> list[CategoryRule]:
        """The user's own rules plus the built-in ones."""
        ...

    async def add(self, user_id: int, data: CategoryRuleData, source: RuleSource) -> CategoryRule:
        """Raises ConflictError if the user already has this pattern."""
        ...

    async def delete(self, user_id: int, rule_id: int) -> bool:
        """Only the user's own rules can be deleted. False if there was nothing to delete."""
        ...
