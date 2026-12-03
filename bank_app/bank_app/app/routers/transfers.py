"""Переводы между счетами и общая история операций клиента."""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import get_current_user
from ..models import Account, Transaction, User
from ..schemas import TransactionOut, TransferIn
from ..services import to_kop
from .accounts import get_own_account

router = APIRouter(prefix="/api", tags=["transfers"])


@router.post("/transfers", response_model=TransactionOut, status_code=201, summary="Перевод по номеру счёта")
def transfer(data: TransferIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    src = get_own_account(db, user, data.from_account_id)
    dst = db.scalar(select(Account).where(Account.number == data.to_account_number, Account.is_closed.is_(False)))
    if dst is None:
        raise HTTPException(404, "Счёт получателя не найден")
    if dst.id == src.id:
        raise HTTPException(400, "Нельзя перевести средства на тот же счёт")

    # Блокируем оба счёта в порядке возрастания id — так исключаются взаимные блокировки (deadlock).
    locked = {
        a.id: a
        for a in db.scalars(
            select(Account).where(Account.id.in_([src.id, dst.id])).order_by(Account.id).with_for_update()
        ).all()
    }
    src, dst = locked[src.id], locked[dst.id]

    kop = to_kop(data.amount)
    if src.balance_kop < kop:
        raise HTTPException(400, "Недостаточно средств")

    # Списание и зачисление выполняются в одной транзакции БД: либо обе операции, либо ни одной.
    src.balance_kop -= kop
    dst.balance_kop += kop
    tx = Transaction(
        kind="transfer",
        from_account_id=src.id,
        to_account_id=dst.id,
        amount_kop=kop,
        description=(data.description or "").strip() or None,
    )
    db.add(tx)
    db.commit()
    db.refresh(tx)
    return tx


@router.get("/transactions", response_model=list[TransactionOut], summary="Все мои операции (с фильтром и пагинацией)")
def all_transactions(
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    kind: str | None = Query(None, pattern="^(deposit|withdraw|transfer|loan)$"),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    my_ids = select(Account.id).where(Account.user_id == user.id)
    stmt = select(Transaction).where(
        or_(Transaction.from_account_id.in_(my_ids), Transaction.to_account_id.in_(my_ids))
    )
    if kind:
        stmt = stmt.where(Transaction.kind == kind)
    stmt = stmt.order_by(Transaction.id.desc()).offset(skip).limit(limit)
    return db.scalars(stmt).all()
