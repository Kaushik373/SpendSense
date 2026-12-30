"""Account service: create, list and edit the places money lives (banks, cards, cash, wallets).

There is no delete: an account with history is archived instead (the database's RESTRICT
foreign key would refuse to delete it anyway), so old transactions keep their account.
"""

import dataclasses
import re

from app.domain.entities import Account, AccountData
from app.domain.errors import InvalidInputError, NotFoundError
from app.domain.repositories import AccountRepository

MAX_NAME_LENGTH = 100
_LAST4_RE = re.compile(r"\d{4}")


class AccountService:
    def __init__(self, accounts: AccountRepository) -> None:
        self._accounts = accounts

    async def list_accounts(self, user_id: int, *, include_archived: bool = False) -> list[Account]:
        return await self._accounts.list(user_id, include_archived=include_archived)

    async def create_account(self, user_id: int, data: AccountData) -> Account:
        return await self._accounts.add(user_id, _clean(data))

    async def update_account(self, user_id: int, account_id: int, data: AccountData) -> Account:
        updated = await self._accounts.update(user_id, account_id, _clean(data))
        if updated is None:
            raise NotFoundError("Account not found")
        return updated


def _clean(data: AccountData) -> AccountData:
    name = data.name.strip()
    if not name:
        raise InvalidInputError("name", "Account name is required")
    if len(name) > MAX_NAME_LENGTH:
        raise InvalidInputError("name", f"Name is longer than {MAX_NAME_LENGTH} characters")

    bank_name = (data.bank_name or "").strip() or None
    if bank_name is not None and len(bank_name) > MAX_NAME_LENGTH:
        raise InvalidInputError(
            "bank_name", f"Bank name is longer than {MAX_NAME_LENGTH} characters"
        )

    last4 = (data.last4 or "").strip() or None
    if last4 is not None and not _LAST4_RE.fullmatch(last4):
        # We store only the last 4 digits, never a full account or card number.
        raise InvalidInputError("last4", "Enter only the last 4 digits")

    return dataclasses.replace(data, name=name, bank_name=bank_name, last4=last4)
