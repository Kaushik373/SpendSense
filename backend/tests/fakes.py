"""Hand-written test doubles. They copy only the tiny part of the real interface our code uses."""

from types import SimpleNamespace
from typing import Any


class FakeResult:
    def __init__(self, row: SimpleNamespace) -> None:
        self._row = row

    def one(self) -> SimpleNamespace:
        return self._row


class FakeSession:
    """Stands in for SQLAlchemy's AsyncSession: `execute()` returns a canned row (or raises)."""

    def __init__(self, row: SimpleNamespace | None = None, error: Exception | None = None) -> None:
        self._row = row
        self._error = error
        self.executed: list[Any] = []

    async def execute(self, statement: Any) -> FakeResult:
        self.executed.append(statement)
        if self._error is not None:
            raise self._error
        assert self._row is not None
        return FakeResult(self._row)
