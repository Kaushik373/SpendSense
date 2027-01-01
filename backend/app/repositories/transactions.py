"""Postgres TransactionRepository."""

import datetime as dt
from collections.abc import Collection
from typing import Any

from sqlalchemy import ColumnElement, Select, delete, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app import models as orm
from app.domain.entities import (
    Transaction,
    TransactionData,
    TransactionFilters,
    TransactionPage,
)
from app.domain.enums import PaymentMethod, TransactionSource

T = orm.Transaction


class SqlTransactionRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(self, user_id: int, data: TransactionData) -> Transaction:
        row = T(user_id=user_id, **_to_columns(data))
        self._session.add(row)
        await self._session.commit()
        await self._session.refresh(row)  # load created_at/updated_at set by the database
        return _to_entity(row)

    async def get(self, user_id: int, transaction_id: int) -> Transaction | None:
        row = await self._get_row(user_id, transaction_id)
        return _to_entity(row) if row else None

    async def update(
        self, user_id: int, transaction_id: int, data: TransactionData
    ) -> Transaction | None:
        row = await self._get_row(user_id, transaction_id)
        if row is None:
            return None
        for name, value in _to_columns(data).items():
            setattr(row, name, value)
        await self._session.commit()
        await self._session.refresh(row)
        return _to_entity(row)

    async def delete(self, user_id: int, transaction_id: int) -> bool:
        result = await self._session.execute(
            delete(T).where(T.id == transaction_id, T.user_id == user_id).returning(T.id)
        )
        await self._session.commit()
        return result.scalar_one_or_none() is not None

    async def existing_dedupe_hashes(self, user_id: int, hashes: Collection[str]) -> set[str]:
        if not hashes:
            return set()
        found = await self._session.scalars(
            select(T.dedupe_hash).where(T.user_id == user_id, T.dedupe_hash.in_(list(hashes)))
        )
        return {h for h in found if h is not None}

    async def non_imported_amounts(
        self, user_id: int, account_id: int, date_from: dt.date, date_to: dt.date
    ) -> list[tuple[dt.date, int]]:
        result = await self._session.execute(
            select(T.date, T.amount_paise).where(
                T.user_id == user_id,
                T.account_id == account_id,
                T.import_id.is_(None),
                T.date.between(date_from, date_to),
            )
        )
        return [(d, a) for d, a in result.all()]

    async def list(
        self, user_id: int, filters: TransactionFilters, *, limit: int, offset: int
    ) -> TransactionPage:
        conditions = _conditions(user_id, filters)

        rows = await self._session.scalars(
            select(T)
            .where(*conditions)
            .order_by(T.date.desc(), T.id.desc())
            .limit(limit)
            .offset(offset)
        )

        # One aggregate query for the totals over ALL matching rows. The database does the
        # maths in exact integers; FILTER (WHERE ...) sums only the rows that match it.
        totals_stmt: Select[Any] = select(
            func.count(),
            func.coalesce(func.sum(T.amount_paise).filter(T.amount_paise < 0), 0),
            func.coalesce(func.sum(T.amount_paise).filter(T.amount_paise > 0), 0),
        ).where(*conditions)
        count, total_out, total_in = (await self._session.execute(totals_stmt)).one()

        return TransactionPage(
            items=[_to_entity(r) for r in rows],
            total_count=count,
            total_out_paise=-int(total_out),
            total_in_paise=int(total_in),
        )

    async def _get_row(self, user_id: int, transaction_id: int) -> orm.Transaction | None:
        return await self._session.scalar(
            select(T).where(T.id == transaction_id, T.user_id == user_id)
        )


def _conditions(user_id: int, f: TransactionFilters) -> list[ColumnElement[bool]]:
    conditions: list[ColumnElement[bool]] = [T.user_id == user_id]
    if f.date_from is not None:
        conditions.append(T.date >= f.date_from)
    if f.date_to is not None:
        conditions.append(T.date <= f.date_to)
    if f.account_id is not None:
        conditions.append(T.account_id == f.account_id)
    if f.category_ids is not None:
        conditions.append(T.category_id.in_(f.category_ids))
    if f.search:
        # Escape LIKE wildcards so a search for "50%" means the text "50%", not "50 + anything".
        escaped = f.search.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        pattern = f"%{escaped}%"
        conditions.append(
            or_(
                T.description_raw.ilike(pattern, escape="\\"),
                T.note.ilike(pattern, escape="\\"),
            )
        )
    return conditions


def _to_columns(data: TransactionData) -> dict[str, Any]:
    return {
        "account_id": data.account_id,
        "category_id": data.category_id,
        "date": data.date,
        "amount_paise": data.amount_paise,
        "description_raw": data.description,
        "payment_method": data.payment_method.value,
        "note": data.note,
        "source": data.source.value,
    }


def _to_entity(row: orm.Transaction) -> Transaction:
    return Transaction(
        id=row.id,
        account_id=row.account_id,
        category_id=row.category_id,
        date=row.date,
        amount_paise=row.amount_paise,
        description=row.description_raw,
        payment_method=PaymentMethod(row.payment_method),
        note=row.note,
        source=TransactionSource(row.source),
        created_at=row.created_at,
        updated_at=row.updated_at,
    )
