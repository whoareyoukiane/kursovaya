"""Начальные данные. Запуск: python -m app.seed"""
from sqlalchemy import select
from sqlalchemy.orm import Session

from .config import ADMIN_EMAIL, ADMIN_PASSWORD
from .db import Base, SessionLocal, engine
from .models import Account, Transaction, User
from .security import hash_password


def ensure_admin(db: Session) -> None:
    if db.scalar(select(User).where(User.email == ADMIN_EMAIL)) is None:
        db.add(
            User(
                email=ADMIN_EMAIL,
                full_name="Администратор банка",
                password_hash=hash_password(ADMIN_PASSWORD),
                role="admin",
            )
        )
        db.commit()


def seed_demo(db: Session) -> None:
    """Демо-клиент с двумя счетами и несколькими операциями."""
    if db.scalar(select(User).where(User.email == "client@bank.local")):
        return
    client = User(
        email="client@bank.local",
        full_name="Иван Петров",
        password_hash=hash_password("Client12345"),
        role="client",
    )
    db.add(client)
    db.flush()
    main = Account(user_id=client.id, number="40817810000000000001", name="Основной", balance_kop=15_000_00)
    savings = Account(user_id=client.id, number="40817810000000000002", name="Накопительный", balance_kop=50_000_00)
    db.add_all([main, savings])
    db.flush()
    db.add_all(
        [
            Transaction(kind="deposit", to_account_id=main.id, amount_kop=20_000_00, description="Пополнение счёта"),
            Transaction(kind="transfer", from_account_id=main.id, to_account_id=savings.id,
                        amount_kop=5_000_00, description="Перевод на накопления"),
            Transaction(kind="deposit", to_account_id=savings.id, amount_kop=45_000_00, description="Пополнение счёта"),
        ]
    )
    db.commit()


if __name__ == "__main__":
    Base.metadata.create_all(engine)
    with SessionLocal() as session:
        ensure_admin(session)
        seed_demo(session)
    print("Готово: admin@bank.local / Admin12345, client@bank.local / Client12345")
