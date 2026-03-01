from __future__ import annotations

from typing import Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from utils.db.models import Label


class LabelRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def list_by_user(self, user_id: int) -> list[Label]:
        stmt = (
            select(Label)
            .where(Label.user_id == user_id)
            .order_by(Label.id.asc())
        )
        return list(self.session.execute(stmt).scalars().all())

    def get_by_id(self, label_id: int) -> Optional[Label]:
        stmt = select(Label).where(Label.id == label_id)
        return self.session.execute(stmt).scalar_one_or_none()

    def get_by_name(self, user_id: int, name: str) -> Optional[Label]:
        stmt = select(Label).where(Label.user_id == user_id, Label.name == name)
        return self.session.execute(stmt).scalar_one_or_none()

    def get_by_index(self, user_id: int, index: int) -> Optional[Label]:
        if index < 1:
            return None
        labels = self.list_by_user(user_id)
        if index > len(labels):
            return None
        return labels[index - 1]

    def create(self, user_id: int, name: str) -> Label:
        label = Label(user_id=user_id, name=name)
        self.session.add(label)
        self.session.flush()
        return label

    def get_or_create(self, user_id: int, name: str) -> Label:
        existing = self.get_by_name(user_id=user_id, name=name)
        if existing is not None:
            return existing
        return self.create(user_id=user_id, name=name)
