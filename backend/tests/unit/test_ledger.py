"""Ledger service rules, tested against in-memory repositories with a fixed "today"."""

import dataclasses
import datetime as dt

import pytest

from app.domain.entities import AccountData
from app.domain.enums import AccountType, Direction, PaymentMethod, TransactionSource
from app.domain.errors import InvalidInputError, NotFoundError
from app.services.ledger import LedgerService, TransactionInput, TransactionQuery
from tests.fake_repos import (
    InMemoryAccountRepository,
    InMemoryCategoryRepository,
    InMemoryTransactionRepository,
)

USER = 1
OTHER_USER = 2
TODAY = dt.date(2026, 12, 30)

# Category ids from InMemoryCategoryRepository
FOOD, GROCERIES, DELIVERY, INCOME, SALARY, TRANSFERS, ATM = 1, 2, 3, 4, 5, 6, 7


@pytest.fixture
def accounts() -> InMemoryAccountRepository:
    return InMemoryAccountRepository()


@pytest.fixture
def transactions() -> InMemoryTransactionRepository:
    return InMemoryTransactionRepository()


@pytest.fixture
def ledger(
    accounts: InMemoryAccountRepository, transactions: InMemoryTransactionRepository
) -> LedgerService:
    return LedgerService(transactions, accounts, InMemoryCategoryRepository(), today=lambda: TODAY)


@pytest.fixture
async def bank_id(accounts: InMemoryAccountRepository) -> int:
    account = await accounts.add(USER, AccountData(name="HDFC Savings", type=AccountType.BANK))
    return account.id


def spend(account_id: int, **overrides: object) -> TransactionInput:
    base = TransactionInput(
        account_id=account_id,
        category_id=DELIVERY,
        date=TODAY,
        amount="250",
        direction=Direction.OUT,
        description="Swiggy",
        payment_method=PaymentMethod.UPI,
    )
    return dataclasses.replace(base, **overrides)


# ------------------------------------------------------------------------- add


async def test_spend_is_stored_negative(ledger: LedgerService, bank_id: int) -> None:
    t = await ledger.add_transaction(USER, spend(bank_id, amount="1,234.50"))
    assert t.amount_paise == -123450
    assert t.source is TransactionSource.MANUAL


async def test_income_is_stored_positive(ledger: LedgerService, bank_id: int) -> None:
    t = await ledger.add_transaction(
        USER,
        spend(bank_id, amount="50000", direction=Direction.IN, category_id=SALARY),
    )
    assert t.amount_paise == 5000000


async def test_source_can_be_set_by_caller(ledger: LedgerService, bank_id: int) -> None:
    t = await ledger.add_transaction(USER, spend(bank_id), source=TransactionSource.CHAT)
    assert t.source is TransactionSource.CHAT


async def test_text_is_trimmed_and_empty_note_becomes_none(
    ledger: LedgerService, bank_id: int
) -> None:
    t = await ledger.add_transaction(USER, spend(bank_id, description="  Zomato ", note="   "))
    assert t.description == "Zomato"
    assert t.note is None


async def test_uncategorised_is_allowed(ledger: LedgerService, bank_id: int) -> None:
    t = await ledger.add_transaction(USER, spend(bank_id, category_id=None))
    assert t.category_id is None


async def test_transfer_category_allows_either_direction(
    ledger: LedgerService, bank_id: int
) -> None:
    out = await ledger.add_transaction(USER, spend(bank_id, category_id=ATM))
    back = await ledger.add_transaction(
        USER, spend(bank_id, category_id=ATM, direction=Direction.IN)
    )
    assert (out.amount_paise, back.amount_paise) == (-25000, 25000)


@pytest.mark.parametrize(
    ("overrides", "field"),
    [
        ({"amount": "0"}, "amount"),
        ({"amount": "-250"}, "amount"),
        ({"amount": "12.345"}, "amount"),
        ({"amount": "abc"}, "amount"),
        ({"description": "   "}, "description"),
        ({"description": "x" * 501}, "description"),
        ({"note": "x" * 2001}, "note"),
        ({"date": TODAY + dt.timedelta(days=1)}, "date"),
        ({"category_id": 999}, "category_id"),
        ({"category_id": SALARY}, "category_id"),  # income category for money out
        ({"category_id": DELIVERY, "direction": Direction.IN}, "category_id"),
    ],
)
async def test_invalid_input_is_rejected(
    ledger: LedgerService, bank_id: int, overrides: dict[str, object], field: str
) -> None:
    with pytest.raises(InvalidInputError) as caught:
        await ledger.add_transaction(USER, spend(bank_id, **overrides))
    assert caught.value.field == field


async def test_unknown_account_is_rejected(ledger: LedgerService) -> None:
    with pytest.raises(InvalidInputError) as caught:
        await ledger.add_transaction(USER, spend(999))
    assert caught.value.field == "account_id"


async def test_cannot_use_another_users_account(
    ledger: LedgerService, accounts: InMemoryAccountRepository
) -> None:
    theirs = await accounts.add(OTHER_USER, AccountData(name="Theirs", type=AccountType.CASH))
    with pytest.raises(InvalidInputError):
        await ledger.add_transaction(USER, spend(theirs.id))


async def test_archived_account_takes_no_new_transactions(
    ledger: LedgerService, accounts: InMemoryAccountRepository
) -> None:
    old = await accounts.add(
        USER, AccountData(name="Old card", type=AccountType.CARD, archived=True)
    )
    with pytest.raises(InvalidInputError, match="archived"):
        await ledger.add_transaction(USER, spend(old.id))


# ---------------------------------------------------------------- update/delete


async def test_update_changes_fields_but_keeps_source(ledger: LedgerService, bank_id: int) -> None:
    t = await ledger.add_transaction(USER, spend(bank_id), source=TransactionSource.CHAT)
    updated = await ledger.update_transaction(
        USER, t.id, spend(bank_id, amount="300", description="Zomato")
    )
    assert (updated.amount_paise, updated.description) == (-30000, "Zomato")
    assert updated.source is TransactionSource.CHAT


async def test_old_transaction_on_archived_account_stays_editable(
    ledger: LedgerService, accounts: InMemoryAccountRepository, bank_id: int
) -> None:
    t = await ledger.add_transaction(USER, spend(bank_id))
    await accounts.update(
        USER, bank_id, AccountData(name="HDFC Savings", type=AccountType.BANK, archived=True)
    )
    updated = await ledger.update_transaction(USER, t.id, spend(bank_id, note="fixed"))
    assert updated.note == "fixed"


async def test_update_missing_transaction(ledger: LedgerService, bank_id: int) -> None:
    with pytest.raises(NotFoundError):
        await ledger.update_transaction(USER, 999, spend(bank_id))


async def test_delete(ledger: LedgerService, bank_id: int) -> None:
    t = await ledger.add_transaction(USER, spend(bank_id))
    await ledger.delete_transaction(USER, t.id)
    with pytest.raises(NotFoundError):
        await ledger.get_transaction(USER, t.id)
    with pytest.raises(NotFoundError):
        await ledger.delete_transaction(USER, t.id)


async def test_other_user_cannot_see_or_delete(ledger: LedgerService, bank_id: int) -> None:
    t = await ledger.add_transaction(USER, spend(bank_id))
    with pytest.raises(NotFoundError):
        await ledger.get_transaction(OTHER_USER, t.id)
    with pytest.raises(NotFoundError):
        await ledger.delete_transaction(OTHER_USER, t.id)


# ------------------------------------------------------------------------ list


@pytest.fixture
async def week(ledger: LedgerService, bank_id: int) -> None:
    """Four transactions across a few days."""
    for day, amount, category, direction, text in [
        (25, "50000", SALARY, Direction.IN, "Salary December"),
        (26, "1200", GROCERIES, Direction.OUT, "BigBasket"),
        (28, "350", DELIVERY, Direction.OUT, "Swiggy"),
        (29, "500", ATM, Direction.OUT, "ATM cash"),
    ]:
        await ledger.add_transaction(
            USER,
            spend(
                bank_id,
                date=dt.date(2026, 12, day),
                amount=amount,
                category_id=category,
                direction=direction,
                description=text,
            ),
        )


@pytest.mark.usefixtures("week")
async def test_list_is_newest_first_with_totals(ledger: LedgerService) -> None:
    page = await ledger.list_transactions(USER, TransactionQuery())
    assert [t.description for t in page.items] == [
        "ATM cash",
        "Swiggy",
        "BigBasket",
        "Salary December",
    ]
    assert page.total_count == 4
    assert page.total_out_paise == 205000  # 1200 + 350 + 500 rupees
    assert page.total_in_paise == 5000000


@pytest.mark.usefixtures("week")
async def test_parent_category_filter_includes_children(ledger: LedgerService) -> None:
    page = await ledger.list_transactions(USER, TransactionQuery(category_id=FOOD))
    assert {t.description for t in page.items} == {"BigBasket", "Swiggy"}


@pytest.mark.usefixtures("week")
async def test_date_range_and_search(ledger: LedgerService) -> None:
    page = await ledger.list_transactions(
        USER,
        TransactionQuery(
            date_from=dt.date(2026, 12, 26), date_to=dt.date(2026, 12, 28), search=" swig "
        ),
    )
    assert [t.description for t in page.items] == ["Swiggy"]


@pytest.mark.usefixtures("week")
async def test_pagination_keeps_totals_for_all_rows(ledger: LedgerService) -> None:
    page = await ledger.list_transactions(USER, TransactionQuery(), page=2, page_size=3)
    assert [t.description for t in page.items] == ["Salary December"]
    assert (page.total_count, page.page, page.page_size) == (4, 2, 3)


@pytest.mark.parametrize(
    ("query", "page", "page_size", "field"),
    [
        (TransactionQuery(), 0, 50, "page"),
        (TransactionQuery(), 1, 101, "page_size"),
        (
            TransactionQuery(date_from=dt.date(2026, 12, 2), date_to=dt.date(2026, 12, 1)),
            1,
            50,
            "date_from",
        ),
    ],
)
async def test_bad_list_requests(
    ledger: LedgerService, query: TransactionQuery, page: int, page_size: int, field: str
) -> None:
    with pytest.raises(InvalidInputError) as caught:
        await ledger.list_transactions(USER, query, page=page, page_size=page_size)
    assert caught.value.field == field
