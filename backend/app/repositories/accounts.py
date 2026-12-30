"""Postgres AccountRepository."""

import dataclasses

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app import models as orm
from app.domain.entities import Account, AccountData
from app.domain.enums import AccountType
from app.domain.errors import ConflictError


class SqlAccountRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def list(self, user_id: int, *, include_archived: bool) -> list[Account]:
        stmt = select(orm.Account).where(orm.Account.user_id == user_id)
        if not include_archived:
            stmt = stmt.where(orm.Account.archived.is_(False))
        rows = await self._session.scalars(stmt.order_by(orm.Account.name))
        return [_to_entity(r) for r in rows]

    async def get(self, user_id: int, account_id: int) -> Account | None:
        row = await self._get_row(user_id, account_id)
        return _to_entity(row) if row else None

    async def add(self, user_id: int, data: AccountData) -> Account:
        row = orm.Account(user_id=user_id, **dataclasses.asdict(data))
        self._session.add(row)
        await self._commit()
        return _to_entity(row)

    async def update(self, user_id: int, account_id: int, data: AccountData) -> Account | None:
        row = await self._get_row(user_id, account_id)
        if row is None:
            return None
        for name, value in dataclasses.asdict(data).items():
            setattr(row, name, value)
        await self._commit()
        await self._session.refresh(row)  # reload updated_at set by the database
        return _to_entity(row)

    async def _get_row(self, user_id: int, account_id: int) -> orm.Account | None:
        return await self._session.scalar(
            select(orm.Account).where(orm.Account.id == account_id, orm.Account.user_id == user_id)
        )

    async def _commit(self) -> None:
        try:
            await self._session.commit()
        except IntegrityError as exc:
            await self._session.rollback()
            if "uq_accounts_user_name" in str(exc.orig):
                raise ConflictError("An account with this name already exists") from exc
            raise


def _to_entity(row: orm.Account) -> Account:
    return Account(
        id=row.id,
        name=row.name,
        type=AccountType(row.type),
        bank_name=row.bank_name,
        last4=row.last4,
        archived=row.archived,
    )
