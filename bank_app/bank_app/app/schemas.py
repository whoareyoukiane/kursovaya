"""Pydantic-схемы: валидация входных данных и формат ответов."""
import re
from datetime import datetime
from decimal import Decimal
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, field_validator

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

Money = Annotated[Decimal, Field(gt=0, le=Decimal("10000000"), max_digits=14, decimal_places=2)]
LoanMoney = Annotated[Decimal, Field(gt=0, le=Decimal("5000000"), max_digits=14, decimal_places=2)]


class ORM(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# ---------- auth ----------
class RegisterIn(BaseModel):
    email: str = Field(max_length=255)
    full_name: str = Field(min_length=2, max_length=120)
    password: str = Field(min_length=8, max_length=128)

    @field_validator("email")
    @classmethod
    def _email(cls, v: str) -> str:
        v = v.strip().lower()
        if not EMAIL_RE.match(v):
            raise ValueError("Некорректный email")
        return v

    @field_validator("password")
    @classmethod
    def _password(cls, v: str) -> str:
        if not (re.search(r"[A-Za-zА-Яа-я]", v) and re.search(r"\d", v)):
            raise ValueError("Пароль должен содержать буквы и цифры")
        return v


class LoginIn(BaseModel):
    email: str = Field(max_length=255)
    password: str = Field(max_length=128)


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    role: str


class UserOut(ORM):
    id: int
    email: str
    full_name: str
    role: str
    is_active: bool
    created_at: datetime


class UserStatusIn(BaseModel):
    is_active: bool


# ---------- accounts ----------
class AccountCreate(BaseModel):
    name: str = Field(min_length=1, max_length=60)


class AccountUpdate(BaseModel):
    name: str = Field(min_length=1, max_length=60)


class AccountOut(ORM):
    id: int
    number: str
    name: str
    balance: float
    is_closed: bool
    created_at: datetime


class AmountIn(BaseModel):
    amount: Money


# ---------- transactions ----------
class TransferIn(BaseModel):
    from_account_id: int = Field(gt=0)
    to_account_number: str = Field(pattern=r"^\d{20}$")
    amount: Money
    description: str | None = Field(default=None, max_length=255)


class TransactionOut(ORM):
    id: int
    kind: str
    from_account_id: int | None
    to_account_id: int | None
    amount: float
    description: str | None
    created_at: datetime


# ---------- loans ----------
class LoanCreate(BaseModel):
    account_id: int = Field(gt=0)
    amount: LoanMoney
    term_months: int = Field(ge=3, le=120)
    purpose: str = Field(min_length=3, max_length=255)


class LoanOut(ORM):
    id: int
    user_id: int
    account_id: int
    amount: float
    term_months: int
    purpose: str
    status: str
    admin_comment: str | None
    monthly_payment: float
    applicant_email: str | None = None
    created_at: datetime
    decided_at: datetime | None


class DecisionIn(BaseModel):
    comment: str | None = Field(default=None, max_length=255)


# ---------- admin ----------
class StatsOut(BaseModel):
    users: int
    accounts: int
    total_balance: float
    transactions: int
    loans_pending: int
    loans_approved: int
    loans_rejected: int
