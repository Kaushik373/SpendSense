"""In-memory repositories: the same interfaces as the Postgres ones, backed by Python dicts.

Services cannot tell the difference, which is the whole point of the Repository pattern:
unit tests run in milliseconds with no database. The Postgres versions are tested separately
against a real database (tests/integration).
"""

import dataclasses
import datetime as dt
import itertools
from collections.abc import Collection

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
from app.domain.enums import CategoryKind, FileType, ImportStatus, MatchType, RuleSource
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
        # Import bookkeeping, kept beside the entity like the extra SQL columns.
        self.dedupe_hash: dict[int, str] = {}
        self.import_id: dict[int, int] = {}
        self._ids = itertools.count(1)

    def add_imported(self, user_id: int, import_id: int, row: ImportedTransaction) -> bool:
        """Insert unless the fingerprint exists (like ON CONFLICT DO NOTHING)."""
        taken = {h for tid, h in self.dedupe_hash.items() if self.rows[tid][0] == user_id}
        if row.dedupe_hash in taken:
            return False
        transaction = _build(next(self._ids), row.data, created_at=FIXED_NOW)
        self.rows[transaction.id] = (user_id, transaction)
        self.dedupe_hash[transaction.id] = row.dedupe_hash
        self.import_id[transaction.id] = import_id
        return True

    async def existing_dedupe_hashes(self, user_id: int, hashes: Collection[str]) -> set[str]:
        return {
            h for tid, h in self.dedupe_hash.items() if self.rows[tid][0] == user_id and h in hashes
        }

    async def non_imported_amounts(
        self, user_id: int, account_id: int, date_from: dt.date, date_to: dt.date
    ) -> list[tuple[dt.date, int]]:
        return [
            (t.date, t.amount_paise)
            for owner, t in self.rows.values()
            if owner == user_id
            and t.account_id == account_id
            and t.id not in self.import_id
            and date_from <= t.date <= date_to
        ]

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
        self.dedupe_hash.pop(transaction_id, None)
        self.import_id.pop(transaction_id, None)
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


class InMemoryBankFormatRepository:
    def __init__(self) -> None:
        self.formats: dict[tuple[int, str], BankFormat] = {}
        self._ids = itertools.count(1)

    async def get_by_signature(self, user_id: int, header_signature: str) -> BankFormat | None:
        return self.formats.get((user_id, header_signature))

    async def save(
        self,
        user_id: int,
        *,
        name: str,
        file_type: FileType,
        header_signature: str,
        mapping: ColumnMapping,
    ) -> BankFormat:
        existing = self.formats.get((user_id, header_signature))
        format_id = existing.id if existing else next(self._ids)
        saved = BankFormat(format_id, name, file_type, header_signature, mapping)
        self.formats[(user_id, header_signature)] = saved
        return saved


class InMemoryImportRepository:
    """Shares the transaction fake, as the SQL version shares the database."""

    def __init__(self, transactions: InMemoryTransactionRepository) -> None:
        self.records: dict[int, tuple[int, ImportRecord]] = {}
        self._transactions = transactions
        self._ids = itertools.count(1)

    async def save(
        self, user_id: int, data: NewImport, rows: list[ImportedTransaction]
    ) -> ImportRecord:
        import_id = next(self._ids)
        added = sum(self._transactions.add_imported(user_id, import_id, r) for r in rows)
        record = ImportRecord(
            id=import_id,
            account_id=data.account_id,
            filename=data.filename,
            file_type=data.file_type,
            bank_format_id=data.bank_format_id,
            status=ImportStatus.COMPLETED,
            rows_in_file=data.rows_in_file,
            rows_added=added,
            rows_duplicate=data.rows_duplicate + (len(rows) - added),
            rows_skipped=data.rows_skipped,
            date_from=data.date_from,
            date_to=data.date_to,
            created_at=FIXED_NOW,
        )
        self.records[import_id] = (user_id, record)
        return record

    async def list(self, user_id: int, *, limit: int) -> list[ImportRecord]:
        mine = [r for owner, r in self.records.values() if owner == user_id]
        return sorted(mine, key=lambda r: r.id, reverse=True)[:limit]

    async def get(self, user_id: int, import_id: int) -> ImportRecord | None:
        owner, record = self.records.get(import_id, (None, None))
        return record if owner == user_id else None

    async def undo(self, user_id: int, import_id: int) -> ImportRecord | None:
        record = await self.get(user_id, import_id)
        if record is None:
            return None
        for tid in [t for t, i in self._transactions.import_id.items() if i == import_id]:
            await self._transactions.delete(user_id, tid)
        undone = dataclasses.replace(record, status=ImportStatus.UNDONE)
        self.records[import_id] = (user_id, undone)
        return undone


class InMemoryCategoryRuleRepository:
    """Starts with a few built-in rules pointing at InMemoryCategoryRepository's ids."""

    def __init__(self) -> None:
        self.rows: dict[int, tuple[int | None, CategoryRule]] = {}
        self._ids = itertools.count(1)
        for pattern, category_id in [
            ("SWIGGY", 3),
            ("ZOMATO", 3),
            ("SWIGGY INSTAMART", 2),
            ("BIGBASKET", 2),
            ("SALARY", 5),
            ("ATM", 7),
            ("ATW", 7),
        ]:
            self._store(
                None, CategoryRuleData(pattern, MatchType.CONTAINS, category_id), RuleSource.SEED
            )

    def _store(
        self, user_id: int | None, data: CategoryRuleData, source: RuleSource
    ) -> CategoryRule:
        rule = CategoryRule(
            id=next(self._ids),
            pattern=data.pattern,
            match_type=data.match_type,
            category_id=data.category_id,
            source=source,
            is_default=user_id is None,
        )
        self.rows[rule.id] = (user_id, rule)
        return rule

    async def list_for_user(self, user_id: int) -> list[CategoryRule]:
        return [r for owner, r in self.rows.values() if owner in (None, user_id)]

    async def add(self, user_id: int, data: CategoryRuleData, source: RuleSource) -> CategoryRule:
        for owner, r in self.rows.values():
            if owner == user_id and (r.pattern, r.match_type) == (data.pattern, data.match_type):
                raise ConflictError("You already have a rule with this pattern")
        return self._store(user_id, data, source)

    async def delete(self, user_id: int, rule_id: int) -> bool:
        owner, _ = self.rows.get(rule_id, (None, None))
        if owner is None or owner != user_id:
            return False
        del self.rows[rule_id]
        return True
