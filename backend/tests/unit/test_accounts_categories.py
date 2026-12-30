"""Account and category service rules."""

import pytest

from app.domain.entities import AccountData
from app.domain.enums import AccountType
from app.domain.errors import ConflictError, InvalidInputError, NotFoundError
from app.services.accounts import AccountService
from app.services.categories import CategoryService
from tests.fake_repos import InMemoryAccountRepository, InMemoryCategoryRepository

USER = 1


@pytest.fixture
def service() -> AccountService:
    return AccountService(InMemoryAccountRepository())


async def test_create_cleans_text(service: AccountService) -> None:
    account = await service.create_account(
        USER, AccountData(name="  HDFC ", type=AccountType.BANK, bank_name=" ", last4=" 1234 ")
    )
    assert (account.name, account.bank_name, account.last4) == ("HDFC", None, "1234")


@pytest.mark.parametrize(
    ("data", "field"),
    [
        (AccountData(name=" ", type=AccountType.CASH), "name"),
        (AccountData(name="x" * 101, type=AccountType.CASH), "name"),
        (AccountData(name="Card", type=AccountType.CARD, last4="12345"), "last4"),
        (AccountData(name="Card", type=AccountType.CARD, last4="12ab"), "last4"),
    ],
)
async def test_invalid_account(service: AccountService, data: AccountData, field: str) -> None:
    with pytest.raises(InvalidInputError) as caught:
        await service.create_account(USER, data)
    assert caught.value.field == field


async def test_duplicate_name_conflicts(service: AccountService) -> None:
    await service.create_account(USER, AccountData(name="Cash", type=AccountType.CASH))
    with pytest.raises(ConflictError):
        await service.create_account(USER, AccountData(name="Cash", type=AccountType.CASH))


async def test_archive_hides_from_default_list(service: AccountService) -> None:
    a = await service.create_account(USER, AccountData(name="Old", type=AccountType.CARD))
    await service.update_account(
        USER, a.id, AccountData(name="Old", type=AccountType.CARD, archived=True)
    )
    assert await service.list_accounts(USER) == []
    assert len(await service.list_accounts(USER, include_archived=True)) == 1


async def test_update_missing_account(service: AccountService) -> None:
    with pytest.raises(NotFoundError):
        await service.update_account(USER, 42, AccountData(name="X", type=AccountType.CASH))


async def test_categories_are_ordered_as_a_tree() -> None:
    repo = InMemoryCategoryRepository()
    repo.categories.reverse()  # whatever order storage returns...
    names = [c.name for c in await CategoryService(repo).list_categories(USER)]
    # ...parents come in id order, each followed by its children
    assert names == [
        "Food & Dining",
        "Groceries",
        "Food delivery",
        "Income",
        "Salary",
        "Transfers",
        "ATM withdrawal",
    ]
