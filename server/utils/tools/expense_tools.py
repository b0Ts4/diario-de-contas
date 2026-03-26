from __future__ import annotations

import os
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import Optional
import unicodedata
from urllib.parse import quote_plus

from agno.run import RunContext
from agno.tools import Toolkit
from sqlalchemy.exc import IntegrityError

from utils.db.engine import get_session
from utils.db.repositories.expense_repository import ExpenseRepository
from utils.db.repositories.label_repository import LabelRepository
from utils.db.repositories.user_repository import UserRepository


class ExpenseDiaryTools(Toolkit):
    CATEGORIES = {
        "alimentacao": "Alimentacao",
        "food": "Alimentacao",
        "mercado": "Alimentacao",
        "restaurante": "Alimentacao",
        "transporte": "Transporte",
        "uber": "Transporte",
        "combustivel": "Transporte",
        "moradia": "Moradia",
        "aluguel": "Moradia",
        "contas": "Contas",
        "internet": "Contas",
        "agua": "Contas",
        "luz": "Contas",
        "saude": "Saude",
        "farmacia": "Saude",
        "educacao": "Educacao",
        "lazer": "Lazer",
        "compras": "Compras",
        "investimentos": "Investimentos",
        "impostos": "Impostos",
        "outros": "Outros",
    }

    SOURCE_TYPES = {"text", "audio", "image", "document", "video"}
    MOTIVATIONAL_MESSAGES = (
        "Parabens! Voce e fera no controle financeiro! 🚀",
        "Excelente registro! Cada passo conta para sua liberdade financeira! 💪",
        "Mandou bem! Organizacao hoje, tranquilidade amanha! ✨",
        "Top demais! Seu diario financeiro esta ficando afiado! 🔥",
    )

    def __init__(self, **kwargs):
        super().__init__(
            name="expense_diary_tools",
            tools=[
                self.set_user_name,
                self.register_expense,
                self.create_label,
                self.list_labels,
                self.assign_label_to_last_expense,
                self.assign_label_to_last_expense_by_index,
                self.get_daily_summary,
                self.get_monthly_summary,
                self.list_recent_expenses,
            ],
            instructions=(
                "Ferramentas para registrar gastos, motivar o usuario, gerenciar labels e consultar resumos por usuario (telefone)."
            ),
            **kwargs,
        )

    def set_user_name(self, name: str, run_context: Optional[RunContext] = None) -> dict:
        phone = self._get_phone(run_context)
        if not phone:
            return {"ok": False, "error": "telefone do usuario nao encontrado no contexto"}

        session_factory = get_session()
        with session_factory() as session:
            users = UserRepository(session)
            user = users.get_or_create_by_phone(phone)
            user.name = name.strip()
            session.commit()
            session.refresh(user)

        return {"ok": True, "phone_number": phone, "name": user.name}

    def register_expense(
        self,
        amount: float,
        description: str,
        category: str,
        run_context: Optional[RunContext] = None,
        spent_at: Optional[str] = None,
        source_type: str = "text",
        raw_input: Optional[str] = None,
        currency: str = "BRL",
        whatsapp_message_id: Optional[str] = None,
        media_id: Optional[str] = None,
    ) -> dict:
        phone = self._get_phone(run_context)
        if not phone:
            return {"ok": False, "error": "telefone do usuario nao encontrado no contexto"}

        normalized_category = self._normalize_category(category)
        normalized_source = source_type.strip().lower()
        if normalized_source not in self.SOURCE_TYPES:
            normalized_source = "text"

        try:
            amount_decimal = Decimal(str(amount)).quantize(Decimal("0.01"))
        except (InvalidOperation, ValueError):
            return {"ok": False, "error": "valor invalido"}

        if amount_decimal <= 0:
            return {"ok": False, "error": "o valor deve ser maior que zero"}

        target_date = self._parse_date(spent_at)

        session_factory = get_session()
        with session_factory() as session:
            users = UserRepository(session)
            expenses = ExpenseRepository(session)
            user = users.get_or_create_by_phone(phone)
            expense = expenses.create(
                user_id=user.id,
                description=description.strip(),
                category=normalized_category,
                amount=amount_decimal,
                spent_at=target_date,
                source_type=normalized_source,
                raw_input=raw_input,
                currency=currency.upper().strip() or "BRL",
                whatsapp_message_id=whatsapp_message_id,
                media_id=media_id,
            )
            try:
                session.commit()
            except IntegrityError:
                session.rollback()
                return {
                    "ok": False,
                    "error": "mensagem ja processada",
                    "whatsapp_message_id": whatsapp_message_id,
                }
            session.refresh(expense)

        return {
            "ok": True,
            "expense_id": expense.id,
            "phone_number": phone,
            "amount": float(expense.amount),
            "category": expense.category,
            "description": expense.description,
            "spent_at": expense.spent_at.isoformat(),
            "source_type": expense.source_type,
            "dashboard_url": self._build_dashboard_url(phone),
            "motivational_message": self._get_motivational_message(expense.id),
            "label_assignment_prompt": (
                "Quer atribuir uma label para esta venda? "
                "Se quiser, me diga a label ou diga 'sim' para eu te mostrar suas labels."
            ),
        }

    def create_label(self, name: str, run_context: Optional[RunContext] = None) -> dict:
        phone = self._get_phone(run_context)
        if not phone:
            return {"ok": False, "error": "telefone do usuario nao encontrado no contexto"}

        normalized_name = self._normalize_label_name(name)
        if not normalized_name:
            return {"ok": False, "error": "nome da label invalido"}

        session_factory = get_session()
        with session_factory() as session:
            users = UserRepository(session)
            labels = LabelRepository(session)
            user = users.get_or_create_by_phone(phone)

            existing = labels.get_by_name(user_id=user.id, name=normalized_name)
            created = False
            if existing is None:
                existing = labels.create(user_id=user.id, name=normalized_name)
                created = True

            session.commit()
            session.refresh(existing)

        return {
            "ok": True,
            "phone_number": phone,
            "label": {"id": existing.id, "name": existing.name},
            "created": created,
        }

    def list_labels(self, run_context: Optional[RunContext] = None) -> dict:
        phone = self._get_phone(run_context)
        if not phone:
            return {"ok": False, "error": "telefone do usuario nao encontrado no contexto"}

        session_factory = get_session()
        with session_factory() as session:
            users = UserRepository(session)
            labels = LabelRepository(session)
            user = users.get_or_create_by_phone(phone)
            rows = labels.list_by_user(user_id=user.id)

        return {
            "ok": True,
            "phone_number": phone,
            "count": len(rows),
            "labels": [
                {"index": idx + 1, "id": label.id, "name": label.name}
                for idx, label in enumerate(rows)
            ],
        }

    def assign_label_to_last_expense(self, label_name: str, run_context: Optional[RunContext] = None) -> dict:
        phone = self._get_phone(run_context)
        if not phone:
            return {"ok": False, "error": "telefone do usuario nao encontrado no contexto"}

        normalized_name = self._normalize_label_name(label_name)
        if not normalized_name:
            return {"ok": False, "error": "nome da label invalido"}

        session_factory = get_session()
        with session_factory() as session:
            users = UserRepository(session)
            expenses = ExpenseRepository(session)
            labels = LabelRepository(session)
            user = users.get_or_create_by_phone(phone)

            latest_expense = expenses.get_latest(user_id=user.id)
            if latest_expense is None:
                return {"ok": False, "error": "nenhum gasto encontrado para atribuir label"}

            label = labels.get_by_name(user_id=user.id, name=normalized_name)
            created = False
            if label is None:
                label = labels.create(user_id=user.id, name=normalized_name)
                created = True

            expense_id = latest_expense.id
            label_payload = {"id": label.id, "name": label.name}
            expenses.set_label(expense_id=latest_expense.id, label_id=label.id)
            session.commit()

        return {
            "ok": True,
            "phone_number": phone,
            "expense_id": expense_id,
            "label": label_payload,
            "label_created": created,
        }

    def assign_label_to_last_expense_by_index(self, label_index: int, run_context: Optional[RunContext] = None) -> dict:
        phone = self._get_phone(run_context)
        if not phone:
            return {"ok": False, "error": "telefone do usuario nao encontrado no contexto"}

        if label_index < 1:
            return {"ok": False, "error": "indice de label invalido"}

        session_factory = get_session()
        with session_factory() as session:
            users = UserRepository(session)
            expenses = ExpenseRepository(session)
            labels = LabelRepository(session)
            user = users.get_or_create_by_phone(phone)

            latest_expense = expenses.get_latest(user_id=user.id)
            if latest_expense is None:
                return {"ok": False, "error": "nenhum gasto encontrado para atribuir label"}

            label = labels.get_by_index(user_id=user.id, index=label_index)
            if label is None:
                available = labels.list_by_user(user_id=user.id)
                return {
                    "ok": False,
                    "error": "indice de label nao encontrado",
                    "available_labels": [
                        {"index": idx + 1, "id": item.id, "name": item.name}
                        for idx, item in enumerate(available)
                    ],
                }

            expense_id = latest_expense.id
            label_payload = {"id": label.id, "name": label.name, "index": label_index}
            expenses.set_label(expense_id=latest_expense.id, label_id=label.id)
            session.commit()

        return {
            "ok": True,
            "phone_number": phone,
            "expense_id": expense_id,
            "label": label_payload,
        }

    def get_daily_summary(self, run_context: Optional[RunContext] = None, target_date: Optional[str] = None) -> dict:
        phone = self._get_phone(run_context)
        if not phone:
            return {"ok": False, "error": "telefone do usuario nao encontrado no contexto"}

        day = self._parse_date(target_date)

        session_factory = get_session()
        with session_factory() as session:
            users = UserRepository(session)
            expenses = ExpenseRepository(session)
            user = users.get_or_create_by_phone(phone)
            summary = expenses.get_daily_totals(user_id=user.id, target_date=day)

        return {
            "ok": True,
            "phone_number": phone,
            "date": day.isoformat(),
            "total": summary["total"],
            "by_category": summary["by_category"],
        }

    def get_monthly_summary(self, run_context: Optional[RunContext] = None, target_month: Optional[str] = None) -> dict:
        phone = self._get_phone(run_context)
        if not phone:
            return {"ok": False, "error": "telefone do usuario nao encontrado no contexto"}

        year, month = self._parse_month(target_month)

        session_factory = get_session()
        with session_factory() as session:
            users = UserRepository(session)
            expenses = ExpenseRepository(session)
            user = users.get_or_create_by_phone(phone)
            summary = expenses.get_monthly_totals(user_id=user.id, year=year, month=month)

        return {
            "ok": True,
            "phone_number": phone,
            "month": f"{year:04d}-{month:02d}",
            "total": summary["total"],
            "by_category": summary["by_category"],
        }

    def list_recent_expenses(self, run_context: Optional[RunContext] = None, limit: int = 10) -> dict:
        phone = self._get_phone(run_context)
        if not phone:
            return {"ok": False, "error": "telefone do usuario nao encontrado no contexto"}

        safe_limit = min(max(limit, 1), 50)
        session_factory = get_session()
        with session_factory() as session:
            users = UserRepository(session)
            expenses = ExpenseRepository(session)
            user = users.get_or_create_by_phone(phone)
            rows = expenses.list_recent(user_id=user.id, limit=safe_limit)

        return {
            "ok": True,
            "phone_number": phone,
            "expenses": [
                {
                    "id": item.id,
                    "amount": float(item.amount),
                    "category": item.category,
                    "description": item.description,
                    "spent_at": item.spent_at.isoformat(),
                    "source_type": item.source_type,
                }
                for item in rows
            ],
        }

    def _get_phone(self, run_context: Optional[RunContext]) -> Optional[str]:
        if run_context is None:
            return None
        phone = getattr(run_context, "user_id", None)
        if not phone:
            return None
        return str(phone).strip()

    def _normalize_category(self, category: str) -> str:
        if not category:
            return "Outros"
        normalized = category.strip().lower()
        normalized = "".join(
            ch for ch in unicodedata.normalize("NFKD", normalized) if not unicodedata.combining(ch)
        )
        return self.CATEGORIES.get(normalized, category.strip().title())

    def _parse_date(self, value: Optional[str]) -> date:
        if not value:
            return date.today()

        cleaned = value.strip()
        patterns = ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y")
        for pattern in patterns:
            try:
                return datetime.strptime(cleaned, pattern).date()
            except ValueError:
                continue

        for pattern in ("%d/%m", "%d-%m"):
            try:
                parsed = datetime.strptime(cleaned, pattern)
                return date(self._get_current_year(), parsed.month, parsed.day)
            except ValueError:
                continue
        return date.today()

    def _parse_month(self, value: Optional[str]) -> tuple[int, int]:
        today = date.today()
        if not value:
            return today.year, today.month

        cleaned = value.strip()
        patterns = ("%Y-%m", "%m/%Y")
        for pattern in patterns:
            try:
                parsed = datetime.strptime(cleaned, pattern)
                return parsed.year, parsed.month
            except ValueError:
                continue
        return today.year, today.month

    def _build_dashboard_url(self, phone_number: str) -> Optional[str]:
        base_url = os.getenv("DASHBOARD_PUBLIC_URL", "").strip()
        if not base_url:
            return None

        separator = "&" if "?" in base_url else "?"
        return f"{base_url}{separator}phone_number={quote_plus(phone_number)}"

    def _normalize_label_name(self, label_name: str) -> str:
        cleaned = " ".join((label_name or "").strip().split())
        if not cleaned:
            return ""
        if len(cleaned) > 60:
            cleaned = cleaned[:60].strip()
        return cleaned

    def _get_motivational_message(self, expense_id: int) -> str:
        index = (expense_id - 1) % len(self.MOTIVATIONAL_MESSAGES)
        return self.MOTIVATIONAL_MESSAGES[index]

    def _get_current_year(self) -> int:
        return date.today().year
