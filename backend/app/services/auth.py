"""Authentication: password hashing, session tokens, and the login rules.

Three small pieces, each with one job (Single Responsibility):
- PasswordHasher  turns a password into a slow, salted hash and checks it (Argon2).
- TokenService    issues and reads signed session tokens (JWT).
- AuthService     the rules: who may log in, how a user is created.
AuthService depends on the PasswordHasher *interface*, so tests can use a fast fake hasher.
"""

import datetime as dt
import re
from dataclasses import dataclass
from typing import Protocol

import jwt
from pwdlib import PasswordHash
from pwdlib.exceptions import PwdlibError

from app.domain.entities import User
from app.domain.errors import AuthenticationError, InvalidInputError
from app.domain.repositories import UserRepository
from app.services.clock import DateTimeClock, utc_now

MIN_PASSWORD_LENGTH = 12
_JWT_ALGORITHM = "HS256"
# Deliberately simple: one "@", something before it, a dot somewhere after it.
_EMAIL_RE = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")

# ---------------------------------------------------------------- password hashing


class PasswordHasher(Protocol):
    def hash(self, password: str) -> str: ...

    def verify(self, password: str, password_hash: str) -> bool: ...


class Argon2PasswordHasher:
    """Argon2id: the current recommended password hash. Slow on purpose (~50 ms), so
    guessing millions of passwords from a stolen hash is impractical."""

    def __init__(self) -> None:
        self._hasher = PasswordHash.recommended()

    def hash(self, password: str) -> str:
        return self._hasher.hash(password)

    def verify(self, password: str, password_hash: str) -> bool:
        try:
            return self._hasher.verify(password, password_hash)
        except PwdlibError:  # malformed or unknown hash format: treat as "no match"
            return False


# ------------------------------------------------------------------ session tokens


@dataclass(frozen=True)
class SessionToken:
    token: str
    expires_at: dt.datetime


class TokenService:
    """Issues JWTs: a signed note saying "user 1, valid until <time>".

    The signature (HMAC-SHA256 with our secret) means nobody can change the user id or the
    expiry without the server noticing. The token is not encrypted, so it holds no secrets.
    """

    def __init__(self, secret: str, lifetime: dt.timedelta, now: DateTimeClock = utc_now) -> None:
        self._secret = secret
        self._lifetime = lifetime
        self._now = now

    def issue(self, user_id: int) -> SessionToken:
        issued_at = self._now()
        expires_at = issued_at + self._lifetime
        claims = {"sub": str(user_id), "iat": issued_at, "exp": expires_at}
        token = jwt.encode(claims, self._secret, algorithm=_JWT_ALGORITHM)
        return SessionToken(token=token, expires_at=expires_at)

    def read_user_id(self, token: str) -> int | None:
        """The user id inside a valid, unexpired token; None for anything else."""
        try:
            claims = jwt.decode(
                token,
                self._secret,
                algorithms=[_JWT_ALGORITHM],  # never let the token choose its own algorithm
                options={"require": ["sub", "exp"]},
            )
            return int(claims["sub"])
        except (jwt.PyJWTError, ValueError):
            return None


# --------------------------------------------------------------------- the rules


class AuthService:
    def __init__(self, users: UserRepository, hasher: PasswordHasher, tokens: TokenService) -> None:
        self._users = users
        self._hasher = hasher
        self._tokens = tokens
        self._dummy_hash: str | None = None

    async def login(self, email: str, password: str) -> SessionToken:
        user = await self._users.get_by_email(_normalise_email(email))
        if user is None:
            # Still spend the time of a real check, so response time does not reveal
            # whether the email exists (a "timing attack").
            self._hasher.verify(password, self._get_dummy_hash())
            raise AuthenticationError("Wrong email or password")
        if not self._hasher.verify(password, user.password_hash):
            raise AuthenticationError("Wrong email or password")
        return self._tokens.issue(user.id)

    async def user_from_token(self, token: str | None) -> User:
        user_id = self._tokens.read_user_id(token) if token else None
        user = await self._users.get_by_id(user_id) if user_id is not None else None
        if user is None:
            raise AuthenticationError("Please log in")
        return user

    async def create_user(self, email: str, password: str) -> User:
        email = _normalise_email(email)
        if not _EMAIL_RE.fullmatch(email):
            raise InvalidInputError("email", "Enter a valid email address")
        _check_password_strength(password)
        return await self._users.add(email, self._hasher.hash(password))

    async def change_password(self, email: str, new_password: str) -> None:
        user = await self._users.get_by_email(_normalise_email(email))
        if user is None:
            raise InvalidInputError("email", "No user with that email")
        _check_password_strength(new_password)
        await self._users.set_password_hash(user.id, self._hasher.hash(new_password))

    def _get_dummy_hash(self) -> str:
        if self._dummy_hash is None:
            self._dummy_hash = self._hasher.hash("not-a-real-password")
        return self._dummy_hash


def _normalise_email(email: str) -> str:
    return email.strip().lower()


def _check_password_strength(password: str) -> None:
    if len(password) < MIN_PASSWORD_LENGTH:
        raise InvalidInputError(
            "password", f"Password must be at least {MIN_PASSWORD_LENGTH} characters"
        )
