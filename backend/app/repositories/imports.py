"""Postgres ImportRepository: the import history row and its transactions, saved together."""

from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app import models as orm
from app.domain.entities import ImportedTransaction, ImportRecord, NewImport
from app.domain.enums import FileType, ImportStatus

I = orm.StatementImport  # noqa: E741 - short alias, like T in transactions.py
T = orm.Transaction

# Postgres allows at most 32,767 parameters per statement; 11 columns x 1000 rows stays well under.
_INSERT_BATCH = 1000


class SqlImportRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def save(
        self, user_id: int, data: NewImport, rows: list[ImportedTransaction]
    ) -> ImportRecord:
        # Everything below runs in ONE database transaction: if anything fails, the rollback
        # removes the history row AND any rows already inserted. Never half an import.
        try:
            record = I(
                user_id=user_id,
                account_id=data.account_id,
                bank_format_id=data.bank_format_id,
                filename=data.filename,
                file_type=data.file_type.value,
                status=ImportStatus.COMPLETED.value,
                rows_in_file=data.rows_in_file,
                rows_added=0,
                rows_duplicate=data.rows_duplicate,
                rows_skipped=data.rows_skipped,
                date_from=data.date_from,
                date_to=data.date_to,
            )
            self._session.add(record)
            await self._session.flush()  # sends the INSERT so the database gives us record.id

            inserted = 0
            for start in range(0, len(rows), _INSERT_BATCH):
                batch = rows[start : start + _INSERT_BATCH]
                stmt = (
                    insert(T)
                    .values([_columns(user_id, record.id, r) for r in batch])
                    # A row imported before (same fingerprint) is silently skipped. This is the
                    # database-level guard behind the preview's "duplicate" check.
                    .on_conflict_do_nothing(constraint="uq_transactions_user_dedupe_hash")
                    .returning(T.id)
                )
                inserted += len((await self._session.execute(stmt)).all())

            record.rows_added = inserted
            record.rows_duplicate = data.rows_duplicate + (len(rows) - inserted)
            await self._session.commit()
        except Exception:
            await self._session.rollback()
            raise
        await self._session.refresh(record)
        return _to_entity(record)

    async def list(self, user_id: int, *, limit: int) -> list[ImportRecord]:
        rows = await self._session.scalars(
            select(I)
            .where(I.user_id == user_id)
            .order_by(I.created_at.desc(), I.id.desc())
            .limit(limit)
        )
        return [_to_entity(r) for r in rows]

    async def get(self, user_id: int, import_id: int) -> ImportRecord | None:
        row = await self._get_row(user_id, import_id)
        return _to_entity(row) if row else None

    async def undo(self, user_id: int, import_id: int) -> ImportRecord | None:
        try:
            row = await self._get_row(user_id, import_id)
            if row is None:
                return None
            await self._session.execute(
                delete(T).where(T.user_id == user_id, T.import_id == import_id)
            )
            row.status = ImportStatus.UNDONE.value
            await self._session.commit()
        except Exception:
            await self._session.rollback()
            raise
        await self._session.refresh(row)
        return _to_entity(row)

    async def _get_row(self, user_id: int, import_id: int) -> orm.StatementImport | None:
        return await self._session.scalar(select(I).where(I.id == import_id, I.user_id == user_id))


def _columns(user_id: int, import_id: int, row: ImportedTransaction) -> dict[str, object]:
    d = row.data
    return {
        "user_id": user_id,
        "account_id": d.account_id,
        "category_id": d.category_id,
        "date": d.date,
        "amount_paise": d.amount_paise,
        "description_raw": d.description,
        "payment_method": d.payment_method.value,
        "note": d.note,
        "source": d.source.value,
        "import_id": import_id,
        "dedupe_hash": row.dedupe_hash,
    }


def _to_entity(row: orm.StatementImport) -> ImportRecord:
    return ImportRecord(
        id=row.id,
        account_id=row.account_id,
        filename=row.filename,
        file_type=FileType(row.file_type),
        bank_format_id=row.bank_format_id,
        status=ImportStatus(row.status),
        rows_in_file=row.rows_in_file,
        rows_added=row.rows_added,
        rows_duplicate=row.rows_duplicate,
        rows_skipped=row.rows_skipped,
        date_from=row.date_from,
        date_to=row.date_to,
        created_at=row.created_at,
    )
