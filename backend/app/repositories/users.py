"""Postgres UserRepository."""

from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app import models as orm
from app.domain.entities import User
from app.domain.errors import ConflictError


class SqlUserRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_by_id(self, user_id: int) -> User | None:
        row = await self._session.get(orm.User, user_id)
        return _to_entity(row) if row else None

    async def get_by_email(self, email: str) -> User | None:
        row = await self._session.scalar(select(orm.User).where(orm.User.email == email))
        return _to_entity(row) if row else None

    async def add(self, email: str, password_hash: str) -> User:
        row = orm.User(email=email, password_hash=password_hash)
        self._session.add(row)
        try:
            await self._session.commit()
        except IntegrityError as exc:
            await self._session.rollback()
            raise ConflictError("A user with this email already exists") from exc
        return _to_entity(row)

    async def set_password_hash(self, user_id: int, password_hash: str) -> None:
        await self._session.execute(
            update(orm.User).where(orm.User.id == user_id).values(password_hash=password_hash)
        )
        await self._session.commit()


def _to_entity(row: orm.User) -> User:
    return User(id=row.id, email=row.email, password_hash=row.password_hash)
