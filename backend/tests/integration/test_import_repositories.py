"""Postgres repositories for imports, saved layouts and rules, against a real database."""

import datetime as dt

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app import models as orm
from app.domain.entities import (
    AccountData,
    CategoryRuleData,
    ColumnMapping,
    ImportedTransaction,
    NewImport,
    TransactionData,
)
from app.domain.enums import (
    AccountType,
    AmountMode,
    FileType,
    ImportStatus,
    MatchType,
    PaymentMethod,
    RuleSource,
    TransactionSource,
)
from app.domain.errors import ConflictError
from app.repositories.accounts import SqlAccountRepository
from app.repositories.bank_formats import SqlBankFormatRepository
from app.repositories.category_rules import SqlCategoryRuleRepository
from app.repositories.imports import SqlImportRepository
from app.repositories.transactions import SqlTransactionRepository

DAY = dt.date(2026, 4, 1)


@pytest.fixture
async def account_id(session: AsyncSession, user_id: int) -> int:
    account = await SqlAccountRepository(session).add(
        user_id, AccountData(name="HDFC", type=AccountType.BANK)
    )
    return account.id


def imported(account_id: int, fingerprint: str, amount: int = -45000) -> ImportedTransaction:
    return ImportedTransaction(
        data=TransactionData(
            account_id=account_id,
            category_id=None,
            date=DAY,
            amount_paise=amount,
            description="UPI-SWIGGY-XXXX8901",
            payment_method=PaymentMethod.UPI,
            note=None,
            source=TransactionSource.IMPORT,
        ),
        dedupe_hash=fingerprint,
    )


def new_import(account_id: int, **overrides: object) -> NewImport:
    values: dict[str, object] = {
        "account_id": account_id,
        "filename": "april.csv",
        "file_type": FileType.CSV,
        "bank_format_id": None,
        "rows_in_file": 2,
        "rows_duplicate": 0,
        "rows_skipped": 0,
        "date_from": DAY,
        "date_to": DAY,
    }
    values.update(overrides)
    return NewImport(**values)  # type: ignore[arg-type]


async def test_save_import_skips_known_fingerprints_and_undo(
    session: AsyncSession, user_id: int, account_id: int
) -> None:
    imports = SqlImportRepository(session)
    transactions = SqlTransactionRepository(session)

    first = await imports.save(
        user_id,
        new_import(account_id),
        [imported(account_id, "a" * 64), imported(account_id, "b" * 64)],
    )
    assert (first.rows_added, first.rows_duplicate, first.status) == (2, 0, ImportStatus.COMPLETED)

    # "b" exists already: ON CONFLICT DO NOTHING skips it and it is counted as a duplicate.
    second = await imports.save(
        user_id,
        new_import(account_id),
        [imported(account_id, "b" * 64), imported(account_id, "c" * 64)],
    )
    assert (second.rows_added, second.rows_duplicate) == (1, 1)
    assert await transactions.existing_dedupe_hashes(user_id, ["a" * 64, "z" * 64]) == {"a" * 64}

    assert [r.id for r in await imports.list(user_id, limit=10)] == [second.id, first.id]
    undone = await imports.undo(user_id, first.id)
    assert undone is not None and undone.status is ImportStatus.UNDONE
    left = await session.scalars(
        select(orm.Transaction.dedupe_hash).where(orm.Transaction.user_id == user_id)
    )
    assert set(left) == {"c" * 64}
    assert await imports.undo(user_id + 10_000, second.id) is None  # not yours


async def test_save_import_is_all_or_nothing(
    session: AsyncSession, user_id: int, account_id: int
) -> None:
    imports = SqlImportRepository(session)
    broken = imported(account_id, "d" * 64, amount=0)  # amount 0 breaks a CHECK constraint
    with pytest.raises(IntegrityError):
        await imports.save(
            user_id, new_import(account_id), [imported(account_id, "e" * 64), broken]
        )
    assert await imports.list(user_id, limit=10) == []
    count = await session.scalars(
        select(orm.Transaction.id).where(orm.Transaction.user_id == user_id)
    )
    assert list(count) == []


async def test_non_imported_amounts_only_sees_typed_in_rows(
    session: AsyncSession, user_id: int, account_id: int
) -> None:
    transactions = SqlTransactionRepository(session)
    await SqlImportRepository(session).save(
        user_id, new_import(account_id), [imported(account_id, "f" * 64)]
    )
    typed = imported(account_id, "unused").data
    await transactions.add(user_id, typed)
    found = await transactions.non_imported_amounts(user_id, account_id, DAY, DAY)
    assert found == [(DAY, -45000)]


async def test_bank_format_upsert(session: AsyncSession, user_id: int) -> None:
    formats = SqlBankFormatRepository(session)
    mapping = ColumnMapping(
        date=0, description=(1, 2), amount_mode=AmountMode.DEBIT_CREDIT, debit=4, credit=5
    )
    saved = await formats.save(
        user_id, name="HDFC CSV", file_type=FileType.CSV, header_signature="s" * 64, mapping=mapping
    )
    assert await formats.get_by_signature(user_id, "s" * 64) == saved
    changed = ColumnMapping(date=1, description=(2,), amount_mode=AmountMode.SIGNED, amount=3)
    again = await formats.save(
        user_id, name="HDFC v2", file_type=FileType.CSV, header_signature="s" * 64, mapping=changed
    )
    assert again.id == saved.id
    assert (await formats.get_by_signature(user_id, "s" * 64)).mapping == changed  # type: ignore[union-attr]
    assert await formats.get_by_signature(user_id + 10_000, "s" * 64) is None


async def test_category_rules(session: AsyncSession, user_id: int, other_user_id: int) -> None:
    rules = SqlCategoryRuleRepository(session)
    built_in = await rules.list_for_user(user_id)
    assert any(r.pattern == "SWIGGY" and r.is_default for r in built_in)  # seeded by 0006

    category_id = built_in[0].category_id
    mine = await rules.add(
        user_id, CategoryRuleData("CHAI POINT", MatchType.CONTAINS, category_id), RuleSource.MANUAL
    )
    assert mine in await rules.list_for_user(user_id)
    assert mine not in await rules.list_for_user(other_user_id)
    with pytest.raises(ConflictError):
        await rules.add(
            user_id,
            CategoryRuleData("CHAI POINT", MatchType.CONTAINS, category_id),
            RuleSource.MANUAL,
        )
    assert await rules.delete(user_id, built_in[0].id) is False  # built-in: never deleted
    assert await rules.delete(other_user_id, mine.id) is False
    assert await rules.delete(user_id, mine.id) is True
