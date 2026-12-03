"""Банковские счета клиента: CRUD, пополнение, снятие, история операций."""
import secrets

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import get_current_user
from ..models import Account, Transaction, User
from ..schemas import AccountCreate, AccountOut, AccountUpdate, AmountIn, TransactionOut
from ..services import to_kop

router = APIRouter(prefix="/api/accounts", tags=["accounts"])

MAX_OPEN_ACCOUNTS = 5


def new_account_number(db: Session) -> str:
    """20-значный номер счёта (префикс 40817810 — текущий счёт физлица в рублях)."""
    while True:
        number = "40817810" + f"{secrets.randbelow(10**12):012d}"
        if db.scalar(select(Account.id).where(Account.number == number)) is None:
            return number


def get_own_account(db: Session, user: User, account_id: int, lock: bool = False) -> Account:
    """Возвращает открытый счёт текущего пользователя. Чужие и закрытые счета -> 404."""
    stmt = select(Account).where(
        Account.id == account_id,
        Account.user_id == user.id,
        Account.is_closed.is_(False),
    )
    if lock:
        stmt = stmt.with_for_update()  # блокировка строки (в PostgreSQL), защита от гонок
    account = db.scalar(stmt)
    if account is None:
        raise HTTPException(404, "Счёт не найден")
    return account


@router.get("", response_model=list[AccountOut], summary="Список моих счетов")
def list_accounts(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    stmt = (
        select(Account)
        .where(Account.user_id == user.id, Account.is_closed.is_(False))
        .order_by(Account.id)
    )
    return db.scalars(stmt).all()


@router.post("", response_model=AccountOut, status_code=201, summary="Открыть счёт")
def create_account(data: AccountCreate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    open_count = db.scalar(
        select(func.count()).select_from(Account).where(Account.user_id == user.id, Account.is_closed.is_(False))
    )
    if open_count >= MAX_OPEN_ACCOUNTS:
        raise HTTPException(409, f"Нельзя открыть больше {MAX_OPEN_ACCOUNTS} счетов")
    account = Account(user_id=user.id, number=new_account_number(db), name=data.name.strip())
    db.add(account)
    db.commit()
    db.refresh(account)
    return account


@router.get("/{account_id}", response_model=AccountOut, summary="Счёт по id")
def get_account(account_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return get_own_account(db, user, account_id)


@router.patch("/{account_id}", response_model=AccountOut, summary="Переименовать счёт")
def rename_account(
    account_id: int, data: AccountUpdate, user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    account = get_own_account(db, user, account_id)
    account.name = data.name.strip()
    db.commit()
    db.refresh(account)
    return account


@router.delete("/{account_id}", status_code=204, summary="Закрыть счёт (остаток должен быть 0)")
def close_account(account_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    account = get_own_account(db, user, account_id, lock=True)
    if account.balance_kop != 0:
        raise HTTPException(409, "Нельзя закрыть счёт с ненулевым остатком")
    account.is_closed = True  # «мягкое» удаление: история операций сохраняется
    db.commit()


@router.post("/{account_id}/deposit", response_model=AccountOut, summary="Пополнить счёт")
def deposit(account_id: int, data: AmountIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    account = get_own_account(db, user, account_id, lock=True)
    kop = to_kop(data.amount)
    account.balance_kop += kop
    db.add(Transaction(kind="deposit", to_account_id=account.id, amount_kop=kop, description="Пополнение счёта"))
    db.commit()
    db.refresh(account)
    return account


@router.post("/{account_id}/withdraw", response_model=AccountOut, summary="Снять наличные")
def withdraw(account_id: int, data: AmountIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    account = get_own_account(db, user, account_id, lock=True)
    kop = to_kop(data.amount)
    if account.balance_kop < kop:
        raise HTTPException(400, "Недостаточно средств")
    account.balance_kop -= kop
    db.add(Transaction(kind="withdraw", from_account_id=account.id, amount_kop=kop, description="Снятие наличных"))
    db.commit()
    db.refresh(account)
    return account


@router.get("/{account_id}/transactions", response_model=list[TransactionOut], summary="История операций по счёту")
def account_transactions(
    account_id: int,
    skip: int = Query(0, ge=0),
    limit: int = Query(10, ge=1, le=100),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    account = get_own_account(db, user, account_id)
    stmt = (
        select(Transaction)
        .where(or_(Transaction.from_account_id == account.id, Transaction.to_account_id == account.id))
        .order_by(Transaction.id.desc())
        .offset(skip)
        .limit(limit)
    )
    return db.scalars(stmt).all()
