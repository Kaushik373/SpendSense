"""Postgres CategoryRuleRepository."""

from sqlalchemy import delete, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app import models as orm
from app.domain.entities import CategoryRule, CategoryRuleData
from app.domain.enums import MatchType, RuleSource
from app.domain.errors import ConflictError

R = orm.CategoryRule


class SqlCategoryRuleRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def list_for_user(self, user_id: int) -> list[CategoryRule]:
        rows = await self._session.scalars(
            select(R).where(or_(R.user_id.is_(None), R.user_id == user_id)).order_by(R.id)
        )
        return [_to_entity(r) for r in rows]

    async def add(self, user_id: int, data: CategoryRuleData, source: RuleSource) -> CategoryRule:
        row = R(
            user_id=user_id,
            pattern=data.pattern,
            match_type=data.match_type.value,
            category_id=data.category_id,
            learned_from=source.value,
        )
        self._session.add(row)
        try:
            await self._session.commit()
        except IntegrityError as exc:
            await self._session.rollback()
            if "uq_category_rules_user_pattern" in str(exc.orig):
                raise ConflictError("You already have a rule with this pattern") from exc
            raise
        return _to_entity(row)

    async def delete(self, user_id: int, rule_id: int) -> bool:
        # `user_id == user_id` also means built-in rules (user_id NULL) can never be deleted.
        result = await self._session.execute(
            delete(R).where(R.id == rule_id, R.user_id == user_id).returning(R.id)
        )
        await self._session.commit()
        return result.scalar_one_or_none() is not None


def _to_entity(row: orm.CategoryRule) -> CategoryRule:
    return CategoryRule(
        id=row.id,
        pattern=row.pattern,
        match_type=MatchType(row.match_type),
        category_id=row.category_id,
        source=RuleSource(row.learned_from),
        is_default=row.user_id is None,
    )
