"""Transactions: list with filters, create, read, edit, delete.

Thin on purpose: convert HTTP input into service input, call the ledger service, convert the
result back. All rules live in app.services.ledger.
"""

import datetime as dt
from typing import Annotated

from fastapi import APIRouter, Query, Response

from app.api.deps import CurrentUser, LedgerServiceDep
from app.schemas.ledger import TransactionIn, TransactionOut, TransactionPageOut
from app.services.ledger import DEFAULT_PAGE_SIZE, TransactionInput, TransactionQuery

router = APIRouter(prefix="/api/transactions", tags=["transactions"])


@router.get("", response_model=TransactionPageOut)
async def list_transactions(
    user: CurrentUser,
    ledger: LedgerServiceDep,
    date_from: dt.date | None = None,
    date_to: dt.date | None = None,
    account_id: int | None = None,
    category_id: Annotated[int | None, Query(description="Includes its child categories")] = None,
    q: Annotated[str | None, Query(max_length=100, description="Search text")] = None,
    page: int = 1,
    page_size: int = DEFAULT_PAGE_SIZE,
) -> TransactionPageOut:
    query = TransactionQuery(
        date_from=date_from,
        date_to=date_to,
        account_id=account_id,
        category_id=category_id,
        search=q,
    )
    result = await ledger.list_transactions(user.id, query, page=page, page_size=page_size)
    return TransactionPageOut.model_validate(result)


@router.post("", response_model=TransactionOut, status_code=201)
async def create_transaction(
    body: TransactionIn, user: CurrentUser, ledger: LedgerServiceDep
) -> TransactionOut:
    transaction = await ledger.add_transaction(user.id, TransactionInput(**body.model_dump()))
    return TransactionOut.model_validate(transaction)


@router.get("/{transaction_id}", response_model=TransactionOut)
async def get_transaction(
    transaction_id: int, user: CurrentUser, ledger: LedgerServiceDep
) -> TransactionOut:
    return TransactionOut.model_validate(await ledger.get_transaction(user.id, transaction_id))


@router.put("/{transaction_id}", response_model=TransactionOut)
async def update_transaction(
    transaction_id: int, body: TransactionIn, user: CurrentUser, ledger: LedgerServiceDep
) -> TransactionOut:
    transaction = await ledger.update_transaction(
        user.id, transaction_id, TransactionInput(**body.model_dump())
    )
    return TransactionOut.model_validate(transaction)


@router.delete("/{transaction_id}", status_code=204)
async def delete_transaction(
    transaction_id: int, user: CurrentUser, ledger: LedgerServiceDep
) -> Response:
    await ledger.delete_transaction(user.id, transaction_id)
    return Response(status_code=204)
