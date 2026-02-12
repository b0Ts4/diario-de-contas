from __future__ import annotations

from typing import Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from utils.db.models import User


class UserRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def get_by_id(self, user_id: int) -> Optional[User]:
        stmt = select(User).where(User.id == user_id)
        return self.session.execute(stmt).scalar_one_or_none()

    def get_by_phone(self, phone_number: str) -> Optional[User]:
        stmt = select(User).where(User.phone_number == phone_number)
        return self.session.execute(stmt).scalar_one_or_none()

    def get_or_create_by_phone(self, phone_number: str, name: Optional[str] = None) -> User:
        user = self.get_by_phone(phone_number)
        if user:
            if name and not user.name:
                user.name = name
            return user

        user = User(phone_number=phone_number, name=name)
        self.session.add(user)
        self.session.flush()
        return user

    def set_name(self, phone_number: str, name: str) -> Optional[User]:
        user = self.get_by_phone(phone_number)
        if user is None:
            return None
        user.name = name
        return user
