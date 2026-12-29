"""The person who owns the data. SpendSense is single-user, but every table still carries
user_id so the data model stays correct if more users are ever added."""

from sqlalchemy import CheckConstraint, Identity, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin


class User(TimestampMixin, Base):
    __tablename__ = "users"
    __table_args__ = (
        # Emails are stored lowercased so "Me@X.com" and "me@x.com" are the same user.
        CheckConstraint("email = lower(email)", name="email_lowercase"),
    )

    id: Mapped[int] = mapped_column(Integer, Identity(), primary_key=True)
    email: Mapped[str] = mapped_column(String(254), unique=True)
    # Only a slow, salted hash (Argon2, step 6) is stored, never the password itself.
    password_hash: Mapped[str] = mapped_column(String(255))
