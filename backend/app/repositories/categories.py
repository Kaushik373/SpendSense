"""Postgres CategoryRepository."""

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app import models as orm
from app.domain.entities import Category
from app.domain.enums import CategoryKind


class SqlCategoryRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def list_visible(self, user_id: int) -> list[Category]:
        rows = await self._session.scalars(
            select(orm.Category)
            .where(or_(orm.Category.user_id.is_(None), orm.Category.user_id == user_id))
            .order_by(orm.Category.id)
        )
        return [
            Category(
                id=r.id,
                name=r.name,
                kind=CategoryKind(r.kind),
                parent_id=r.parent_id,
                is_default=r.user_id is None,
            )
            for r in rows
        ]
