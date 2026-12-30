"""Domain errors: what can go wrong in business terms, independent of HTTP.

Services raise these; the API layer maps them to status codes in one place (app.api.errors),
and later the MCP tools will map the same errors to structured tool errors.
"""


class DomainError(Exception):
    """Base class for all expected, explainable failures."""

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class NotFoundError(DomainError):
    """The thing does not exist, or belongs to someone else (we don't reveal which)."""


class InvalidInputError(DomainError):
    """The input breaks a business rule. `field` says which input was wrong."""

    def __init__(self, field: str, message: str) -> None:
        super().__init__(message)
        self.field = field


class ConflictError(DomainError):
    """The change clashes with existing data (e.g. a duplicate account name)."""


class AuthenticationError(DomainError):
    """Wrong email or password, or a missing/expired session."""
