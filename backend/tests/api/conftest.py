"""API test setup: the real app and routes, with in-memory repositories plugged in.

`app.dependency_overrides` swaps a provider for another function. We swap the four Postgres
repositories for fakes, Argon2 for a fast fake hasher, and "today" for a fixed date. Everything
in between (routes, schemas, services, error handlers) is the real code.
"""

import asyncio
import datetime as dt
from collections.abc import Iterator
from dataclasses import dataclass, field

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api import deps
from tests.fake_repos import (
    FakeHasher,
    InMemoryAccountRepository,
    InMemoryBankFormatRepository,
    InMemoryCategoryRepository,
    InMemoryCategoryRuleRepository,
    InMemoryImportRepository,
    InMemoryTransactionRepository,
    InMemoryUserRepository,
)

TODAY = dt.date(2026, 12, 30)
EMAIL = "me@example.com"
PASSWORD = "correct horse battery"


@dataclass
class Store:
    users: InMemoryUserRepository = field(default_factory=InMemoryUserRepository)
    accounts: InMemoryAccountRepository = field(default_factory=InMemoryAccountRepository)
    categories: InMemoryCategoryRepository = field(default_factory=InMemoryCategoryRepository)
    transactions: InMemoryTransactionRepository = field(
        default_factory=InMemoryTransactionRepository
    )
    formats: InMemoryBankFormatRepository = field(default_factory=InMemoryBankFormatRepository)
    rules: InMemoryCategoryRuleRepository = field(default_factory=InMemoryCategoryRuleRepository)
    imports: InMemoryImportRepository = field(init=False)

    def __post_init__(self) -> None:
        self.imports = InMemoryImportRepository(self.transactions)


@pytest.fixture
def store() -> Store:
    return Store()


@pytest.fixture
def api(app: FastAPI, store: Store) -> Iterator[TestClient]:
    app.dependency_overrides.update(
        {
            deps.get_user_repository: lambda: store.users,
            deps.get_account_repository: lambda: store.accounts,
            deps.get_category_repository: lambda: store.categories,
            deps.get_transaction_repository: lambda: store.transactions,
            deps.get_bank_format_repository: lambda: store.formats,
            deps.get_category_rule_repository: lambda: store.rules,
            deps.get_import_repository: lambda: store.imports,
            deps.get_password_hasher: FakeHasher,
            deps.get_today: lambda: lambda: TODAY,
        }
    )
    with TestClient(app) as client:
        yield client


@pytest.fixture
def user_exists(store: Store) -> None:
    asyncio.run(store.users.add(EMAIL, FakeHasher().hash(PASSWORD)))


@pytest.fixture
def logged_in(api: TestClient, user_exists: None) -> TestClient:
    """A client holding a valid session cookie (TestClient keeps cookies like a browser)."""
    response = api.post("/api/auth/login", json={"email": EMAIL, "password": PASSWORD})
    assert response.status_code == 200
    return api
