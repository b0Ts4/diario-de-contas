from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Optional

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from utils.db.models import Expense, ExpenseLabel


class ExpenseRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def create(
        self,
        user_id: int,
        description: str,
        category: str,
        amount: Decimal,
        spent_at: date,
        source_type: str = "text",
        currency: str = "BRL",
        whatsapp_message_id: Optional[str] = None,
        media_id: Optional[str] = None,
        raw_input: Optional[str] = None,
    ) -> Expense:
        expense = Expense(
            user_id=user_id,
            description=description,
            category=category,
            amount=amount,
            spent_at=spent_at,
            source_type=source_type,
            currency=currency,
            whatsapp_message_id=whatsapp_message_id,
            media_id=media_id,
            raw_input=raw_input,
        )
        self.session.add(expense)
        return expense

    def list_recent(self, user_id: int, limit: int = 10) -> list[Expense]:
        stmt = (
            select(Expense)
            .where(Expense.user_id == user_id)
            .order_by(Expense.spent_at.desc(), Expense.id.desc())
            .limit(limit)
        )
        return list(self.session.execute(stmt).scalars().all())

    def get_latest(self, user_id: int) -> Optional[Expense]:
        stmt = (
            select(Expense)
            .where(Expense.user_id == user_id)
            .order_by(Expense.spent_at.desc(), Expense.id.desc())
            .limit(1)
        )
        return self.session.execute(stmt).scalar_one_or_none()

    def set_label(self, expense_id: int, label_id: int) -> ExpenseLabel:
        stmt = select(ExpenseLabel).where(ExpenseLabel.expense_id == expense_id)
        expense_label = self.session.execute(stmt).scalar_one_or_none()
        if expense_label is None:
            expense_label = ExpenseLabel(expense_id=expense_id, label_id=label_id)
            self.session.add(expense_label)
            self.session.flush()
            return expense_label

        expense_label.label_id = label_id
        self.session.flush()
        return expense_label

    def get_daily_totals(self, user_id: int, target_date: date) -> dict:
        total_stmt = select(func.coalesce(func.sum(Expense.amount), 0)).where(
            Expense.user_id == user_id,
            Expense.spent_at == target_date,
        )
        category_stmt = (
            select(Expense.category, func.coalesce(func.sum(Expense.amount), 0).label("total"))
            .where(Expense.user_id == user_id, Expense.spent_at == target_date)
            .group_by(Expense.category)
            .order_by(func.sum(Expense.amount).desc())
        )

        total = self.session.execute(total_stmt).scalar_one()
        by_category_rows = self.session.execute(category_stmt).all()

        return {
            "total": float(total),
            "by_category": [
                {"category": row.category, "total": float(row.total)}
                for row in by_category_rows
            ],
        }

    def get_monthly_totals(self, user_id: int, year: int, month: int) -> dict:
        total_stmt = select(func.coalesce(func.sum(Expense.amount), 0)).where(
            Expense.user_id == user_id,
            func.extract("year", Expense.spent_at) == year,
            func.extract("month", Expense.spent_at) == month,
        )
        category_stmt = (
            select(Expense.category, func.coalesce(func.sum(Expense.amount), 0).label("total"))
            .where(
                Expense.user_id == user_id,
                func.extract("year", Expense.spent_at) == year,
                func.extract("month", Expense.spent_at) == month,
            )
            .group_by(Expense.category)
            .order_by(func.sum(Expense.amount).desc())
        )

        total = self.session.execute(total_stmt).scalar_one()
        by_category_rows = self.session.execute(category_stmt).all()

        return {
            "total": float(total),
            "by_category": [
                {"category": row.category, "total": float(row.total)}
                for row in by_category_rows
            ],
        }
