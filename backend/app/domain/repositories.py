"""Repository interfaces (the Repository pattern).

A repository hides *how* data is stored behind a small set of methods. Services depend only
on these Protocols, so the storage can be swapped (Postgres in the app, an in-memory fake in
tests) without changing a line of service code.

`Protocol` = structural typing: any class with these methods fits, no inheritance needed.
Every method takes `user_id`, so one user can never read or change another user's data.
"""

from typing import Protocol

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

    async def list(
        self, user_id: int, filters: TransactionFilters, *, limit: int, offset: int
    ) -> TransactionPage:
        """Newest first. Totals cover every matching row, not just this page."""
        ...
