from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy import func, select

from utils.db.engine import get_session
from utils.db.models import Expense, ExpenseLabel, Label, User

dashboard_router = APIRouter(prefix="/dashboard", tags=["Dashboard"])


def _coerce_days(days: int) -> int:
    return max(7, min(days, 365))


def _as_float(value: Decimal | int | float | None) -> float:
    if value is None:
        return 0.0
    return float(value)


def _normalize_phone(phone_number: str) -> str:
    normalized = "".join(ch for ch in (phone_number or "").strip() if ch.isdigit())
    if len(normalized) < 8:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="phone_number invalido",
        )
    return normalized


def _resolve_user(phone_number: str) -> dict:
    normalized_phone = _normalize_phone(phone_number)

    session_factory = get_session()
    with session_factory() as session:
        stmt = select(User).where(User.phone_number == normalized_phone)
        user = session.execute(stmt).scalar_one_or_none()
        if user is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="usuario nao encontrado para o phone_number informado",
            )
        return {"id": user.id, "name": user.name, "phone_number": user.phone_number}


def _period(days: int) -> tuple[date, date]:
    end_date = date.today()
    start_date = end_date - timedelta(days=days - 1)
    return start_date, end_date


def _parse_month(month: str | None) -> tuple[int, int] | None:
    if not month:
        return None

    try:
        year_str, month_str = month.split("-", 1)
        year = int(year_str)
        month_number = int(month_str)
    except (ValueError, AttributeError):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="month deve estar no formato YYYY-MM",
        ) from None

    if month_number < 1 or month_number > 12:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="month deve estar no formato YYYY-MM",
        )

    return year, month_number


@dashboard_router.get("/overview")
def get_overview(
    phone_number: str = Query(..., min_length=8, max_length=32),
    days: int = Query(30, ge=1, le=365),
) -> dict:
    safe_days = _coerce_days(days)
    user = _resolve_user(phone_number)
    start_date, end_date = _period(safe_days)

    previous_end = start_date - timedelta(days=1)
    previous_start = previous_end - timedelta(days=safe_days - 1)

    session_factory = get_session()
    with session_factory() as session:
        current_filters = [Expense.user_id == user["id"], Expense.spent_at >= start_date, Expense.spent_at <= end_date]
        previous_filters = [
            Expense.user_id == user["id"],
            Expense.spent_at >= previous_start,
            Expense.spent_at <= previous_end,
        ]

        current_totals_stmt = select(
            func.coalesce(func.sum(Expense.amount), 0).label("total"),
            func.count(Expense.id).label("transactions"),
        ).where(*current_filters)

        previous_total_stmt = select(func.coalesce(func.sum(Expense.amount), 0)).where(*previous_filters)

        top_category_stmt = (
            select(
                Expense.category.label("category"),
                func.coalesce(func.sum(Expense.amount), 0).label("total"),
            )
            .where(*current_filters)
            .group_by(Expense.category)
            .order_by(func.sum(Expense.amount).desc())
            .limit(1)
        )

        current_totals = session.execute(current_totals_stmt).one()
        previous_total = session.execute(previous_total_stmt).scalar_one()
        top_category = session.execute(top_category_stmt).first()

    current_total = _as_float(current_totals.total)
    previous_total_float = _as_float(previous_total)
    transactions = int(current_totals.transactions or 0)
    average_daily = current_total / safe_days if safe_days else 0.0
    change_percentage = 0.0
    if previous_total_float > 0:
        change_percentage = ((current_total - previous_total_float) / previous_total_float) * 100

    return {
        "period": {"days": safe_days, "start_date": start_date.isoformat(), "end_date": end_date.isoformat()},
        "user": user,
        "totals": {
            "amount": round(current_total, 2),
            "transactions": transactions,
            "average_daily": round(average_daily, 2),
            "vs_previous_period_percentage": round(change_percentage, 2),
        },
        "top_category": {
            "name": top_category.category if top_category else None,
            "amount": round(_as_float(top_category.total), 2) if top_category else 0.0,
        },
    }


@dashboard_router.get("/by-category")
def get_by_category(
    phone_number: str = Query(..., min_length=8, max_length=32),
    days: int = Query(30, ge=1, le=365),
) -> dict:
    safe_days = _coerce_days(days)
    user = _resolve_user(phone_number)
    start_date, end_date = _period(safe_days)

    session_factory = get_session()
    with session_factory() as session:
        filters = [Expense.user_id == user["id"], Expense.spent_at >= start_date, Expense.spent_at <= end_date]

        rows_stmt = (
            select(
                Expense.category.label("category"),
                func.coalesce(func.sum(Expense.amount), 0).label("total"),
                func.count(Expense.id).label("transactions"),
            )
            .where(*filters)
            .group_by(Expense.category)
            .order_by(func.sum(Expense.amount).desc())
        )
        rows = session.execute(rows_stmt).all()

    total_amount = sum(_as_float(row.total) for row in rows)

    categories = []
    for row in rows:
        value = _as_float(row.total)
        percentage = (value / total_amount * 100) if total_amount > 0 else 0.0
        categories.append(
            {
                "category": row.category,
                "amount": round(value, 2),
                "transactions": int(row.transactions or 0),
                "percentage": round(percentage, 2),
            }
        )

    return {
        "period": {"days": safe_days, "start_date": start_date.isoformat(), "end_date": end_date.isoformat()},
        "user": user,
        "total_amount": round(total_amount, 2),
        "categories": categories,
    }


@dashboard_router.get("/daily-series")
def get_daily_series(
    phone_number: str = Query(..., min_length=8, max_length=32),
    days: int = Query(30, ge=1, le=365),
) -> dict:
    safe_days = _coerce_days(days)
    user = _resolve_user(phone_number)
    start_date, end_date = _period(safe_days)

    session_factory = get_session()
    with session_factory() as session:
        filters = [Expense.user_id == user["id"], Expense.spent_at >= start_date, Expense.spent_at <= end_date]

        rows_stmt = (
            select(Expense.spent_at.label("spent_at"), func.coalesce(func.sum(Expense.amount), 0).label("total"))
            .where(*filters)
            .group_by(Expense.spent_at)
            .order_by(Expense.spent_at.asc())
        )
        rows = session.execute(rows_stmt).all()

    amount_by_day = {row.spent_at: _as_float(row.total) for row in rows}
    series = []
    cursor = start_date
    while cursor <= end_date:
        series.append({"date": cursor.isoformat(), "amount": round(amount_by_day.get(cursor, 0.0), 2)})
        cursor += timedelta(days=1)

    return {
        "period": {"days": safe_days, "start_date": start_date.isoformat(), "end_date": end_date.isoformat()},
        "user": user,
        "series": series,
    }


@dashboard_router.get("/recent")
def get_recent(
    phone_number: str = Query(..., min_length=8, max_length=32),
    limit: int = Query(12, ge=1, le=100),
) -> dict:
    user = _resolve_user(phone_number)

    session_factory = get_session()
    with session_factory() as session:
        stmt = (
            select(
                Expense.id,
                Expense.description,
                Expense.category,
                Expense.amount,
                Expense.currency,
                Expense.source_type,
                Expense.spent_at,
                User.id.label("user_id"),
                User.name.label("user_name"),
                User.phone_number.label("phone_number"),
                Label.name.label("label_name"),
            )
            .join(User, User.id == Expense.user_id)
            .outerjoin(ExpenseLabel, ExpenseLabel.expense_id == Expense.id)
            .outerjoin(Label, Label.id == ExpenseLabel.label_id)
            .where(Expense.user_id == user["id"])
            .order_by(Expense.spent_at.desc(), Expense.id.desc())
            .limit(limit)
        )
        rows = session.execute(stmt).all()

    expenses = [
        {
            "id": row.id,
            "description": row.description,
            "category": row.category,
            "amount": round(_as_float(row.amount), 2),
            "currency": row.currency,
            "source_type": row.source_type,
            "spent_at": row.spent_at.isoformat(),
            "label_name": row.label_name,
            "user": {"id": row.user_id, "name": row.user_name, "phone_number": row.phone_number},
        }
        for row in rows
    ]

    return {"user": user, "count": len(expenses), "expenses": expenses}


@dashboard_router.get("/expenses")
def get_expenses(
    phone_number: str = Query(..., min_length=8, max_length=32),
    month: str | None = Query(None, pattern=r"^\d{4}-\d{2}$"),
) -> dict:
    user = _resolve_user(phone_number)
    selected_month = _parse_month(month)

    session_factory = get_session()
    with session_factory() as session:
        available_months_stmt = (
            select(
                func.extract("year", Expense.spent_at).label("year"),
                func.extract("month", Expense.spent_at).label("month"),
            )
            .where(Expense.user_id == user["id"])
            .group_by(
                func.extract("year", Expense.spent_at),
                func.extract("month", Expense.spent_at),
            )
            .order_by(
                func.extract("year", Expense.spent_at).desc(),
                func.extract("month", Expense.spent_at).desc(),
            )
        )
        available_month_rows = session.execute(available_months_stmt).all()
        available_months = [f"{int(row.year):04d}-{int(row.month):02d}" for row in available_month_rows]

        if selected_month is None and available_months:
            selected_value = available_months[0]
            selected_month = _parse_month(selected_value)
        else:
            selected_value = month

        filters = [Expense.user_id == user["id"]]
        if selected_month is not None:
            filters.extend(
                [
                    func.extract("year", Expense.spent_at) == selected_month[0],
                    func.extract("month", Expense.spent_at) == selected_month[1],
                ]
            )

        stmt = (
            select(
                Expense.id,
                Expense.description,
                Expense.category,
                Expense.amount,
                Expense.currency,
                Expense.source_type,
                Expense.spent_at,
                Label.name.label("label_name"),
            )
            .outerjoin(ExpenseLabel, ExpenseLabel.expense_id == Expense.id)
            .outerjoin(Label, Label.id == ExpenseLabel.label_id)
            .where(*filters)
            .order_by(Expense.spent_at.desc(), Expense.id.desc())
        )
        rows = session.execute(stmt).all()

    expenses = [
        {
            "id": row.id,
            "description": row.description,
            "category": row.category,
            "amount": round(_as_float(row.amount), 2),
            "currency": row.currency,
            "source_type": row.source_type,
            "spent_at": row.spent_at.isoformat(),
            "label_name": row.label_name,
        }
        for row in rows
    ]

    total_amount = round(sum(item["amount"] for item in expenses), 2)

    return {
        "user": user,
        "selected_month": selected_value,
        "available_months": available_months,
        "count": len(expenses),
        "total_amount": total_amount,
        "expenses": expenses,
    }


@dashboard_router.get("/users")
def get_users(phone_number: str = Query(..., min_length=8, max_length=32)) -> dict:
    user = _resolve_user(phone_number)

    session_factory = get_session()
    with session_factory() as session:
        stmt = (
            select(
                User.id,
                User.name,
                User.phone_number,
                func.count(Expense.id).label("transactions"),
                func.coalesce(func.sum(Expense.amount), 0).label("total_amount"),
            )
            .outerjoin(Expense, Expense.user_id == User.id)
            .where(User.id == user["id"])
            .group_by(User.id, User.name, User.phone_number)
        )
        row = session.execute(stmt).first()

    if not row:
        return {"count": 0, "users": []}

    return {
        "count": 1,
        "users": [
            {
                "id": row.id,
                "name": row.name,
                "phone_number": row.phone_number,
                "transactions": int(row.transactions or 0),
                "total_amount": round(_as_float(row.total_amount), 2),
            }
        ],
    }
