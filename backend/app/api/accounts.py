"""Accounts: list, create, edit (archive instead of delete)."""

from fastapi import APIRouter

from app.api.deps import AccountServiceDep, CurrentUser
from app.domain.entities import AccountData
from app.schemas.ledger import AccountIn, AccountOut

router = APIRouter(prefix="/api/accounts", tags=["accounts"])


@router.get("", response_model=list[AccountOut])
async def list_accounts(
    user: CurrentUser, service: AccountServiceDep, include_archived: bool = False
) -> list[AccountOut]:
    accounts = await service.list_accounts(user.id, include_archived=include_archived)
    return [AccountOut.model_validate(a) for a in accounts]


@router.post("", response_model=AccountOut, status_code=201)
async def create_account(
    body: AccountIn, user: CurrentUser, service: AccountServiceDep
) -> AccountOut:
    account = await service.create_account(user.id, AccountData(**body.model_dump()))
    return AccountOut.model_validate(account)


@router.put("/{account_id}", response_model=AccountOut)
async def update_account(
    account_id: int, body: AccountIn, user: CurrentUser, service: AccountServiceDep
) -> AccountOut:
    account = await service.update_account(user.id, account_id, AccountData(**body.model_dump()))
    return AccountOut.model_validate(account)
