"""Панель администратора: пользователи, решения по кредитам, статистика."""
import datetime as dt

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from ..db import get_db
from ..deps import require_admin
from ..models import Account, LoanApplication, Transaction, User, utcnow
from ..schemas import DecisionIn, LoanOut, StatsOut, UserOut, UserStatusIn

router = APIRouter(prefix="/api/admin", tags=["admin"])


@router.get("/stats", response_model=StatsOut, summary="Сводная статистика банка")
def stats(_admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    users = db.scalar(select(func.count()).select_from(User))
    accounts = db.scalar(select(func.count()).select_from(Account).where(Account.is_closed.is_(False)))
    total_kop = db.scalar(
        select(func.coalesce(func.sum(Account.balance_kop), 0)).where(Account.is_closed.is_(False))
    )
    transactions = db.scalar(select(func.count()).select_from(Transaction))
    by_status = dict(db.execute(select(LoanApplication.status, func.count()).group_by(LoanApplication.status)).all())
    return StatsOut(
        users=users,
        accounts=accounts,
        total_balance=total_kop / 100,
        transactions=transactions,
        loans_pending=by_status.get("pending", 0),
        loans_approved=by_status.get("approved", 0),
        loans_rejected=by_status.get("rejected", 0),
    )


@router.get("/users", response_model=list[UserOut], summary="Список пользователей (поиск и пагинация)")
def list_users(
    q: str | None = Query(None, max_length=100),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    stmt = select(User)
    if q:
        pattern = f"%{q.strip()}%"
        stmt = stmt.where(User.email.ilike(pattern) | User.full_name.ilike(pattern))
    return db.scalars(stmt.order_by(User.id).offset(skip).limit(limit)).all()


@router.patch("/users/{user_id}", response_model=UserOut, summary="Заблокировать / разблокировать пользователя")
def set_user_status(
    user_id: int, data: UserStatusIn, admin: User = Depends(require_admin), db: Session = Depends(get_db)
):
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(404, "Пользователь не найден")
    if user.id == admin.id:
        raise HTTPException(400, "Нельзя заблокировать самого себя")
    user.is_active = data.is_active
    db.commit()
    db.refresh(user)
    return user


@router.get("/loans", response_model=list[LoanOut], summary="Все заявки на кредит")
def list_loans(
    status: str | None = Query(None, pattern="^(pending|approved|rejected)$"),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    stmt = select(LoanApplication).options(joinedload(LoanApplication.applicant))
    if status:
        stmt = stmt.where(LoanApplication.status == status)
    return db.scalars(stmt.order_by(LoanApplication.id.desc()).offset(skip).limit(limit)).all()


def _get_pending_loan(db: Session, loan_id: int) -> LoanApplication:
    loan = db.scalar(
        select(LoanApplication).options(joinedload(LoanApplication.applicant)).where(LoanApplication.id == loan_id)
    )
    if loan is None:
        raise HTTPException(404, "Заявка не найдена")
    if loan.status != "pending":
        raise HTTPException(409, "Решение по заявке уже принято")
    return loan


@router.post("/loans/{loan_id}/approve", response_model=LoanOut, summary="Одобрить кредит (деньги зачисляются на счёт)")
def approve_loan(
    loan_id: int, data: DecisionIn, _admin: User = Depends(require_admin), db: Session = Depends(get_db)
):
    loan = _get_pending_loan(db, loan_id)
    account = db.scalar(select(Account).where(Account.id == loan.account_id).with_for_update())
    if account is None or account.is_closed:
        raise HTTPException(409, "Счёт зачисления закрыт — одобрить заявку нельзя")
    account.balance_kop += loan.amount_kop
    db.add(
        Transaction(
            kind="loan",
            to_account_id=account.id,
            amount_kop=loan.amount_kop,
            description=f"Выдача кредита по заявке №{loan.id}",
        )
    )
    loan.status = "approved"
    loan.admin_comment = (data.comment or "").strip() or None
    loan.decided_at = utcnow()
    db.commit()
    db.refresh(loan)
    return loan


@router.post("/loans/{loan_id}/reject", response_model=LoanOut, summary="Отклонить заявку на кредит")
def reject_loan(
    loan_id: int, data: DecisionIn, _admin: User = Depends(require_admin), db: Session = Depends(get_db)
):
    loan = _get_pending_loan(db, loan_id)
    loan.status = "rejected"
    loan.admin_comment = (data.comment or "").strip() or None
    loan.decided_at = utcnow()
    db.commit()
    db.refresh(loan)
    return loan
