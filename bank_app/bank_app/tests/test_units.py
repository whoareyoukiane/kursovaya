"""Юнит-тесты чистой бизнес-логики и безопасности (без HTTP и БД)."""
from decimal import Decimal

from app.security import create_token, decode_token, hash_password, verify_password
from app.services import annuity_payment, to_kop


def test_to_kop_exact():
    assert to_kop(Decimal("1000.50")) == 100050
    assert to_kop(Decimal("0.01")) == 1
    assert to_kop(Decimal("19.99")) == 1999  # без ошибок округления float


def test_annuity_payment():
    payment = annuity_payment(100_000_00, 12, rate=0.15)
    assert 9000 < payment < 9050
    assert annuity_payment(120_000_00, 12, rate=0) == 10000.0


def test_password_hash_is_salted_and_verifiable():
    h1, h2 = hash_password("Secret123"), hash_password("Secret123")
    assert h1 != h2                      # соль делает хеши разными
    assert "Secret123" not in h1         # пароль не хранится в открытом виде
    assert verify_password("Secret123", h1)
    assert not verify_password("secret123", h1)
    assert not verify_password("Secret123", "битая-строка")


def test_jwt_roundtrip():
    payload = decode_token(create_token(42, "client"))
    assert payload["sub"] == "42" and payload["role"] == "client"
