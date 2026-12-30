"""Request and response shapes (the HTTP contract) for auth, accounts, categories and
transactions. Pydantic checks types and sizes; business rules live in the services.

Money in requests is a *string* ("250.50"), never a JSON number: JSON numbers become floats,
and floats cannot hold money exactly. Money in responses is integer paise.
"""

import datetime as dt

from pydantic import BaseModel, ConfigDict, Field

from app.domain.enums import (
    AccountType,
    CategoryKind,
    Direction,
    PaymentMethod,
    TransactionSource,
)


class _FromEntity(BaseModel):
    # Lets `Model.model_validate(entity)` read fields from our dataclasses.
    model_config = ConfigDict(from_attributes=True)


# ------------------------------------------------------------------------ auth


class LoginRequest(BaseModel):
    email: str = Field(max_length=254)
    password: str = Field(max_length=1024)


class LoginResponse(BaseModel):
    token: str
    expires_at: dt.datetime


class MeResponse(_FromEntity):
    id: int
    email: str


# -------------------------------------------------------------------- accounts


class AccountIn(BaseModel):
    name: str = Field(max_length=100, examples=["HDFC Savings"])
    type: AccountType
    bank_name: str | None = Field(default=None, max_length=100)
    last4: str | None = Field(default=None, max_length=4, examples=["1234"])
    archived: bool = False


class AccountOut(_FromEntity):
    id: int
    name: str
    type: AccountType
    bank_name: str | None
    last4: str | None
    archived: bool


# ------------------------------------------------------------------ categories


class CategoryOut(_FromEntity):
    id: int
    name: str
    kind: CategoryKind
    parent_id: int | None
    is_default: bool


# ---------------------------------------------------------------- transactions


class TransactionIn(BaseModel):
    account_id: int
    category_id: int | None = None
    date: dt.date
    amount: str = Field(max_length=32, examples=["250.50"], description="Rupees, positive")
    direction: Direction
    description: str = Field(max_length=500, examples=["Swiggy"])
    payment_method: PaymentMethod
    note: str | None = Field(default=None, max_length=2000)


class TransactionOut(_FromEntity):
    id: int
    account_id: int
    category_id: int | None
    date: dt.date
    amount_paise: int = Field(description="Signed: negative = money out, positive = money in")
    description: str
    payment_method: PaymentMethod
    note: str | None
    source: TransactionSource
    created_at: dt.datetime
    updated_at: dt.datetime


class TransactionPageOut(_FromEntity):
    items: list[TransactionOut]
    total_count: int
    total_out_paise: int = Field(description="Money out across all matching rows (positive)")
    total_in_paise: int
    page: int
    page_size: int
