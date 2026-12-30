"""Shared FastAPI dependencies: this file is where the app is *wired together*.

Each provider builds one piece from the pieces below it:
    session -> repositories -> services -> routes
Routes only ask for a service (or the current user); they never build anything themselves.
Tests swap any provider with `app.dependency_overrides[...]`, e.g. Postgres repositories ->
in-memory fakes. This one file is the "composition root" of the app.
"""

import datetime as dt
from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.config import Settings
from app.domain.entities import User
from app.domain.repositories import (
    AccountRepository,
    CategoryRepository,
    TransactionRepository,
    UserRepository,
)
from app.repositories.accounts import SqlAccountRepository
from app.repositories.categories import SqlCategoryRepository
from app.repositories.transactions import SqlTransactionRepository
from app.repositories.users import SqlUserRepository
from app.services.accounts import AccountService
from app.services.auth import Argon2PasswordHasher, AuthService, PasswordHasher, TokenService
from app.services.categories import CategoryService
from app.services.clock import DateClock, today_ist
from app.services.ledger import LedgerService

SESSION_COOKIE = "spendsense_session"

# ------------------------------------------------------------- infrastructure


def get_app_settings(request: Request) -> Settings:
    """The Settings this app was created with (see create_app), not a fresh global copy."""
    return request.app.state.settings


SettingsDep = Annotated[Settings, Depends(get_app_settings)]


async def get_session(request: Request) -> AsyncIterator[AsyncSession]:
    """Give the route one database session for this request, and always close it afterwards.

    The session factory was created on startup and stored on `app.state` (see `main.py`).
    """
    session_factory: async_sessionmaker[AsyncSession] = request.app.state.session_factory
    async with session_factory() as session:
        yield session  # the route runs here; when it finishes (or crashes), the session is closed


SessionDep = Annotated[AsyncSession, Depends(get_session)]


def get_today() -> DateClock:
    return today_ist


# ---------------------------------------------------------------- repositories


def get_user_repository(session: SessionDep) -> UserRepository:
    return SqlUserRepository(session)


def get_account_repository(session: SessionDep) -> AccountRepository:
    return SqlAccountRepository(session)


def get_category_repository(session: SessionDep) -> CategoryRepository:
    return SqlCategoryRepository(session)


def get_transaction_repository(session: SessionDep) -> TransactionRepository:
    return SqlTransactionRepository(session)


# -------------------------------------------------------------------- services


def get_password_hasher() -> PasswordHasher:
    return Argon2PasswordHasher()


def get_token_service(settings: SettingsDep) -> TokenService:
    return TokenService(
        settings.jwt_secret.get_secret_value(), dt.timedelta(days=settings.session_days)
    )


def get_auth_service(
    users: Annotated[UserRepository, Depends(get_user_repository)],
    hasher: Annotated[PasswordHasher, Depends(get_password_hasher)],
    tokens: Annotated[TokenService, Depends(get_token_service)],
) -> AuthService:
    return AuthService(users, hasher, tokens)


def get_account_service(
    accounts: Annotated[AccountRepository, Depends(get_account_repository)],
) -> AccountService:
    return AccountService(accounts)


def get_category_service(
    categories: Annotated[CategoryRepository, Depends(get_category_repository)],
) -> CategoryService:
    return CategoryService(categories)


def get_ledger_service(
    transactions: Annotated[TransactionRepository, Depends(get_transaction_repository)],
    accounts: Annotated[AccountRepository, Depends(get_account_repository)],
    categories: Annotated[CategoryRepository, Depends(get_category_repository)],
    today: Annotated[DateClock, Depends(get_today)],
) -> LedgerService:
    return LedgerService(transactions, accounts, categories, today)


AuthServiceDep = Annotated[AuthService, Depends(get_auth_service)]
AccountServiceDep = Annotated[AccountService, Depends(get_account_service)]
CategoryServiceDep = Annotated[CategoryService, Depends(get_category_service)]
LedgerServiceDep = Annotated[LedgerService, Depends(get_ledger_service)]

# ----------------------------------------------------------------- current user


async def get_current_user(request: Request, auth: AuthServiceDep) -> User:
    """The logged-in user, from the session cookie. Raises AuthenticationError (-> 401)."""
    return await auth.user_from_token(request.cookies.get(SESSION_COOKIE))


CurrentUser = Annotated[User, Depends(get_current_user)]
