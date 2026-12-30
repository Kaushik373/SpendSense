"""Create the SpendSense login (or reset its password).

    cd backend
    uv run python -m app.cli.create_user                 # asks for email and password
    uv run python -m app.cli.create_user --reset         # change the password of an existing user

The password is typed hidden (getpass), checked twice, and only its Argon2 hash is stored.
It is never printed, logged or passed on the command line (where shell history would keep it).
"""

import argparse
import asyncio
import datetime as dt
import getpass
import sys

from app.config import get_settings
from app.db import build_engine, build_session_factory
from app.domain.errors import DomainError
from app.repositories.users import SqlUserRepository
from app.services.auth import Argon2PasswordHasher, AuthService, TokenService


def _read_password(from_stdin: bool) -> str:
    if from_stdin:  # for scripts: `echo "$PW" | ... --password-stdin`
        return sys.stdin.readline().rstrip("\n")
    first = getpass.getpass("Password (min 12 characters, hidden): ")
    if getpass.getpass("Repeat password: ") != first:
        raise SystemExit("Passwords do not match. Nothing was changed.")
    return first


async def _run(email: str, password: str, reset: bool) -> str:
    settings = get_settings()
    engine = build_engine(settings.database_url.get_secret_value())
    try:
        async with build_session_factory(engine)() as session:
            tokens = TokenService(settings.jwt_secret.get_secret_value(), dt.timedelta(days=1))
            auth = AuthService(SqlUserRepository(session), Argon2PasswordHasher(), tokens)
            if reset:
                await auth.change_password(email, password)
                return f"Password changed for {email.strip().lower()}."
            user = await auth.create_user(email, password)
            return f"Created user {user.email} (id {user.id}). You can now log in."
    finally:
        await engine.dispose()


def main() -> None:
    parser = argparse.ArgumentParser(description="Create the SpendSense user or reset its password")
    parser.add_argument("--email", help="login email (asked if omitted)")
    parser.add_argument("--reset", action="store_true", help="change an existing user's password")
    parser.add_argument("--password-stdin", action="store_true", help="read password from stdin")
    args = parser.parse_args()

    email = args.email or input("Email: ")
    password = _read_password(args.password_stdin)
    try:
        print(asyncio.run(_run(email, password, args.reset)))
    except DomainError as exc:
        raise SystemExit(f"Error: {exc.message}") from None


if __name__ == "__main__":
    main()
