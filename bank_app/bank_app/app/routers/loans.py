"""Заявки клиента на кредит: создание, просмотр, отзыв."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import get_current_user
from ..models import LoanApplication, User
from ..schemas import LoanCreate, LoanOut
from ..services import to_kop
from .accounts import get_own_account

router = APIRouter(prefix="/api/loans", tags=["loans"])

MAX_PENDING_LOANS = 3


def _get_own_loan(db: Session, user: User, loan_id: int) -> LoanApplication:
    loan = db.scalar(select(LoanApplication).where(LoanApplication.id == loan_id, LoanApplication.user_id == user.id))
    if loan is None:
        raise HTTPException(404, "Заявка не найдена")
    return loan


@router.get("", response_model=list[LoanOut], summary="Мои заявки на кредит")
def list_loans(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    stmt = select(LoanApplication).where(LoanApplication.user_id == user.id).order_by(LoanApplication.id.desc())
    return db.scalars(stmt).all()


@router.post("", response_model=LoanOut, status_code=201, summary="Подать заявку на кредит")
def create_loan(data: LoanCreate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    account = get_own_account(db, user, data.account_id)  # счёт зачисления должен принадлежать клиенту
    pending = db.scalar(
        select(func.count())
        .select_from(LoanApplication)
        .where(LoanApplication.user_id == user.id, LoanApplication.status == "pending")
    )
    if pending >= MAX_PENDING_LOANS:
        raise HTTPException(409, f"Нельзя иметь больше {MAX_PENDING_LOANS} заявок на рассмотрении")
    loan = LoanApplication(
        user_id=user.id,
        account_id=account.id,
        amount_kop=to_kop(data.amount),
        term_months=data.term_months,
        purpose=data.purpose.strip(),
    )
    db.add(loan)
    db.commit()
    db.refresh(loan)
    return loan


@router.get("/{loan_id}", response_model=LoanOut, summary="Заявка по id")
def get_loan(loan_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return _get_own_loan(db, user, loan_id)


@router.delete("/{loan_id}", status_code=204, summary="Отозвать заявку (только на рассмотрении)")
def delete_loan(loan_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    loan = _get_own_loan(db, user, loan_id)
    if loan.status != "pending":
        raise HTTPException(409, "Можно отозвать только заявку на рассмотрении")
    db.delete(loan)
    db.commit()
