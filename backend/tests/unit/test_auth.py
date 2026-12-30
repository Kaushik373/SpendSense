"""Password hashing, session tokens and login rules."""

import datetime as dt

import jwt
import pytest

from app.domain.errors import AuthenticationError, ConflictError, InvalidInputError
from app.services.auth import Argon2PasswordHasher, AuthService, TokenService
from tests.fake_repos import FIXED_NOW, InMemoryUserRepository

SECRET = "test-secret-that-is-at-least-32-characters-long"
PASSWORD = "correct horse battery"


class FakeHasher:
    """Fast stand-in for Argon2 (which is slow on purpose)."""

    def hash(self, password: str) -> str:
        return f"hashed:{password}"

    def verify(self, password: str, password_hash: str) -> bool:
        return password_hash == f"hashed:{password}"


@pytest.fixture
def tokens() -> TokenService:
    return TokenService(SECRET, dt.timedelta(days=7))


@pytest.fixture
def auth(tokens: TokenService) -> AuthService:
    return AuthService(InMemoryUserRepository(), FakeHasher(), tokens)


# ------------------------------------------------------------------- hashing


def test_argon2_hash_is_salted_and_verifiable() -> None:
    hasher = Argon2PasswordHasher()
    first, second = hasher.hash(PASSWORD), hasher.hash(PASSWORD)
    assert first.startswith("$argon2id$")
    assert first != second  # random salt: same password, different hashes
    assert hasher.verify(PASSWORD, first)
    assert not hasher.verify("wrong password!", first)
    assert not hasher.verify(PASSWORD, "not-a-hash")


# -------------------------------------------------------------------- tokens


def test_token_round_trip(tokens: TokenService) -> None:
    session = tokens.issue(7)
    assert tokens.read_user_id(session.token) == 7


def test_expired_token_is_rejected() -> None:
    past = TokenService(SECRET, dt.timedelta(days=7), now=lambda: FIXED_NOW - dt.timedelta(days=30))
    assert past.read_user_id(past.issue(7).token) is None


def test_tampered_or_foreign_tokens_are_rejected(tokens: TokenService) -> None:
    good = tokens.issue(7).token
    other_secret = TokenService("another-secret-that-is-at-least-32-chars", dt.timedelta(days=1))
    unsigned = jwt.encode({"sub": "7", "exp": 9999999999}, key="", algorithm="none")
    assert tokens.read_user_id(other_secret.issue(7).token) is None
    assert tokens.read_user_id(unsigned) is None
    assert tokens.read_user_id(good[:-2] + "xx") is None
    assert tokens.read_user_id("garbage") is None


# --------------------------------------------------------------------- login


async def test_login_success_and_session_lookup(auth: AuthService) -> None:
    user = await auth.create_user("Me@Example.com ", PASSWORD)
    assert user.email == "me@example.com"
    session = await auth.login("ME@example.com", PASSWORD)
    assert (await auth.user_from_token(session.token)).id == user.id


@pytest.mark.parametrize(
    ("email", "password"), [("me@example.com", "wrong-password"), ("nobody@example.com", PASSWORD)]
)
async def test_login_failures_look_the_same(auth: AuthService, email: str, password: str) -> None:
    await auth.create_user("me@example.com", PASSWORD)
    with pytest.raises(AuthenticationError, match="Wrong email or password"):
        await auth.login(email, password)


@pytest.mark.parametrize("token", [None, "", "garbage"])
async def test_no_valid_session(auth: AuthService, token: str | None) -> None:
    with pytest.raises(AuthenticationError):
        await auth.user_from_token(token)


async def test_token_for_deleted_user_is_rejected(auth: AuthService, tokens: TokenService) -> None:
    with pytest.raises(AuthenticationError):
        await auth.user_from_token(tokens.issue(99).token)


async def test_create_user_rules(auth: AuthService) -> None:
    with pytest.raises(InvalidInputError) as bad_email:
        await auth.create_user("not-an-email", PASSWORD)
    assert bad_email.value.field == "email"
    with pytest.raises(InvalidInputError) as short:
        await auth.create_user("me@example.com", "short")
    assert short.value.field == "password"
    await auth.create_user("me@example.com", PASSWORD)
    with pytest.raises(ConflictError):
        await auth.create_user("ME@example.com", PASSWORD)


async def test_change_password(auth: AuthService) -> None:
    await auth.create_user("me@example.com", PASSWORD)
    await auth.change_password("me@example.com", "a brand new password")
    await auth.login("me@example.com", "a brand new password")
    with pytest.raises(AuthenticationError):
        await auth.login("me@example.com", PASSWORD)
