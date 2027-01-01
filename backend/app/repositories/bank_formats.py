"""Postgres BankFormatRepository. The mapping is stored as JSON (JSONB)."""

import dataclasses
from typing import Any

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app import models as orm
from app.domain.entities import BankFormat, ColumnMapping
from app.domain.enums import AmountMode, FileType

B = orm.BankFormat


class SqlBankFormatRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_by_signature(self, user_id: int, header_signature: str) -> BankFormat | None:
        row = await self._session.scalar(
            select(B).where(B.user_id == user_id, B.header_signature == header_signature)
        )
        return _to_entity(row) if row else None

    async def save(
        self,
        user_id: int,
        *,
        name: str,
        file_type: FileType,
        header_signature: str,
        mapping: ColumnMapping,
    ) -> BankFormat:
        # Upsert: INSERT, or if this layout is already saved, UPDATE its mapping in place.
        values = {
            "name": name,
            "file_type": file_type.value,
            "column_mapping": mapping_to_json(mapping),
        }
        stmt = (
            insert(B)
            .values(user_id=user_id, header_signature=header_signature, **values)
            .on_conflict_do_update(constraint="uq_bank_formats_user_signature", set_=values)
            .returning(B.id)
        )
        format_id = (await self._session.execute(stmt)).scalar_one()
        await self._session.commit()
        return BankFormat(format_id, name, file_type, header_signature, mapping)


def mapping_to_json(mapping: ColumnMapping) -> dict[str, Any]:
    data = dataclasses.asdict(mapping)
    data["description"] = list(mapping.description)
    data["amount_mode"] = mapping.amount_mode.value
    return data


def mapping_from_json(data: dict[str, Any]) -> ColumnMapping:
    return ColumnMapping(
        **{
            **data,
            "description": tuple(data["description"]),
            "amount_mode": AmountMode(data["amount_mode"]),
        }
    )


def _to_entity(row: orm.BankFormat) -> BankFormat:
    return BankFormat(
        id=row.id,
        name=row.name,
        file_type=FileType(row.file_type),
        header_signature=row.header_signature,
        mapping=mapping_from_json(row.column_mapping),
    )
