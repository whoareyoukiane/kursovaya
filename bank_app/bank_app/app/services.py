"""Чистые функции бизнес-логики (без обращения к БД)."""
from decimal import Decimal

from .config import LOAN_RATE


def to_kop(amount: Decimal) -> int:
    """Рубли (Decimal) -> копейки (int). Деньги хранятся целыми числами, чтобы не терять точность."""
    return int((Decimal(amount) * 100).to_integral_value())


def annuity_payment(amount_kop: int, months: int, rate: float = LOAN_RATE) -> float:
    """Ежемесячный аннуитетный платёж по кредиту."""
    principal = amount_kop / 100
    r = rate / 12
    if r == 0:
        return round(principal / months, 2)
    return round(principal * r / (1 - (1 + r) ** -months), 2)
