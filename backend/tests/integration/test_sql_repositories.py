"""The Postgres repositories must behave exactly like the in-memory fakes the unit tests use."""

import datetime as dt

import pytest
from sqlalchemy import delete, func, select
from sqlalchemy.exc import DataError, IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app import models as orm
from app.domain.entities import AccountData, TransactionData, TransactionFilters
from app.domain.enums import AccountType, CategoryKind, PaymentMethod, TransactionSource
from app.domain.errors import ConflictError
from app.repositories.accounts import SqlAccountRepository
from app.repositories.categories import SqlCategoryRepository
from app.repositories.transactions import SqlTransactionRepository
from app.repositories.users import SqlUserRepository

ALL = TransactionFilters()


def data(account_id: int, **overrides: object) -> TransactionData:
    values: dict[str, object] = {
        "account_id": account_id,
        "category_id": None,
        "date": dt.date(2026, 12, 29),
        "amount_paise": -25050,
        "description": "Swiggy",
        "payment_method": PaymentMethod.UPI,
        "note": None,
        "source": TransactionSource.MANUAL,
    }
    values.update(overrides)
    return TransactionData(**values)  # type: ignore[arg-type]


@pytest.fixture
async def account_id(session: AsyncSession, user_id: int) -> int:
    account = await SqlAccountRepository(session).add(
        user_id, AccountData(name="HDFC", type=AccountType.BANK, last4="1234")
    )
    return account.id


# ------------------------------------------------------------------------ users


async def test_users(session: AsyncSession, user_id: int) -> None:
    repo = SqlUserRepository(session)
    user = await repo.get_by_id(user_id)
    assert user is not None
    assert await repo.get_by_email(user.email) == user
    with pytest.raises(ConflictError):
        await repo.add(user.email, "hash")
    await repo.set_password_hash(user_id, "new-hash")
    assert (await repo.get_by_id(user_id)).password_hash == "new-hash"  # type: ignore[union-attr]


# --------------------------------------------------------------------- accounts


async def test_accounts(session: AsyncSession, user_id: int, other_user_id: int) -> None:
    repo = SqlAccountRepository(session)
    cash = await repo.add(user_id, AccountData(name="Cash", type=AccountType.CASH))
    assert cash.type is AccountType.CASH
    assert await repo.get(other_user_id, cash.id) is None  # not visible to someone else

    with pytest.raises(ConflictError):
        await repo.add(user_id, AccountData(name="Cash", type=AccountType.CASH))
    # The same name is fine for a different user.
    await repo.add(other_user_id, AccountData(name="Cash", type=AccountType.CASH))

    updated = await repo.update(
        user_id, cash.id, AccountData(name="Wallet cash", type=AccountType.CASH, archived=True)
    )
    assert updated is not None and updated.archived
    assert await repo.list(user_id, include_archived=False) == []
    assert [a.name for a in await repo.list(user_id, include_archived=True)] == ["Wallet cash"]
    assert await repo.update(other_user_id, cash.id, AccountData("x", AccountType.CASH)) is None


@pytest.mark.parametrize(
    ("last4", "error"),
    [
        ("41111", DataError),  # too long for VARCHAR(4): rejected by the column type
        ("12ab", IntegrityError),  # 4 characters but not digits: rejected by the CHECK
    ],
)
async def test_database_refuses_bad_last4(
    session: AsyncSession, user_id: int, last4: str, error: type[Exception]
) -> None:
    # Even if a bug skipped the service's validation, the database itself says no.
    session.add(orm.Account(user_id=user_id, name="Card", type="card", last4=last4))
    with pytest.raises(error):
        await session.commit()
    await session.rollback()


# ------------------------------------------------------------------- categories


async def test_default_categories_are_seeded(session: AsyncSession, user_id: int) -> None:
    categories = await SqlCategoryRepository(session).list_visible(user_id)
    by_name = {c.name: c for c in categories}
    assert len(categories) == 58
    assert by_name["Food delivery"].parent_id == by_name["Food & Dining"].id
    assert by_name["Salary"].kind is CategoryKind.INCOME
    assert by_name["Credit card bill"].kind is CategoryKind.TRANSFER
    assert all(c.is_default for c in categories)


# ----------------------------------------------------------------- transactions


async def test_transaction_crud(session: AsyncSession, user_id: int, account_id: int) -> None:
    repo = SqlTransactionRepository(session)
    created = await repo.add(user_id, data(account_id, note="lunch"))
    assert created.amount_paise == -25050
    assert created.created_at.tzinfo is not None

    assert await repo.get(user_id, created.id) == created
    updated = await repo.update(user_id, created.id, data(account_id, amount_paise=-30000))
    assert updated is not None and updated.amount_paise == -30000 and updated.note is None

    assert await repo.delete(user_id, created.id) is True
    assert await repo.get(user_id, created.id) is None
    assert await repo.delete(user_id, created.id) is False


async def test_transactions_are_private(
    session: AsyncSession, user_id: int, other_user_id: int, account_id: int
) -> None:
    repo = SqlTransactionRepository(session)
    created = await repo.add(user_id, data(account_id))
    assert await repo.get(other_user_id, created.id) is None
    assert await repo.update(other_user_id, created.id, data(account_id)) is None
    assert await repo.delete(other_user_id, created.id) is False
    assert (await repo.list(other_user_id, ALL, limit=50, offset=0)).total_count == 0


async def test_list_filters_order_and_totals(
    session: AsyncSession, user_id: int, account_id: int
) -> None:
    categories = {c.name: c.id for c in await SqlCategoryRepository(session).list_visible(user_id)}
    repo = SqlTransactionRepository(session)
    rows = [
        data(
            account_id,
            date=dt.date(2026, 12, 1),
            amount_paise=5000000,
            description="Salary",
            category_id=categories["Salary"],
        ),
        data(
            account_id,
            date=dt.date(2026, 12, 5),
            amount_paise=-120000,
            description="BigBasket",
            category_id=categories["Groceries"],
        ),
        data(
            account_id,
            date=dt.date(2026, 12, 5),
            amount_paise=-35000,
            description="Swiggy",
            note="50% off_deal",
            category_id=categories["Food delivery"],
        ),
        data(account_id, date=dt.date(2026, 12, 20), amount_paise=-50000, description="ATM"),
    ]
    for row in rows:
        await repo.add(user_id, row)

    page = await repo.list(user_id, ALL, limit=2, offset=0)
    # Newest first; on the same date, the later-created row first.
    assert [t.description for t in page.items] == ["ATM", "Swiggy"]
    assert (page.total_count, page.total_out_paise, page.total_in_paise) == (4, 205000, 5000000)

    food = frozenset({categories["Groceries"], categories["Food delivery"]})
    food_page = await repo.list(user_id, TransactionFilters(category_ids=food), limit=50, offset=0)
    assert {t.description for t in food_page.items} == {"BigBasket", "Swiggy"}

    dated = await repo.list(
        user_id,
        TransactionFilters(date_from=dt.date(2026, 12, 2), date_to=dt.date(2026, 12, 19)),
        limit=50,
        offset=0,
    )
    assert dated.total_count == 2

    # Search is case-insensitive, also matches the note, and treats % and _ literally.
    assert [
        t.description
        for t in (
            await repo.list(user_id, TransactionFilters(search="bigbask"), limit=50, offset=0)
        ).items
    ] == ["BigBasket"]
    assert [
        t.description
        for t in (
            await repo.list(user_id, TransactionFilters(search="50% off_"), limit=50, offset=0)
        ).items
    ] == ["Swiggy"]
    assert (
        await repo.list(user_id, TransactionFilters(search="5_%"), limit=50, offset=0)
    ).total_count == 0


async def test_account_with_transactions_cannot_be_deleted_but_user_can(
    session: AsyncSession, account_id: int
) -> None:
    owner = await session.scalar(select(orm.Account.user_id).where(orm.Account.id == account_id))
    assert owner is not None
    await SqlTransactionRepository(session).add(owner, data(account_id))

    with pytest.raises(IntegrityError):
        await session.execute(delete(orm.Account).where(orm.Account.id == account_id))
    await session.rollback()

    # Deleting the user cascades to accounts AND transactions (needs NO ACTION, migration 0004).
    await session.execute(delete(orm.User).where(orm.User.id == owner))
    await session.commit()
    remaining = await session.scalar(
        select(func.count()).select_from(orm.Transaction).where(orm.Transaction.user_id == owner)
    )
    assert remaining == 0
