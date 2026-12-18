"""User repository for authentication and RBAC lookups."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.models import Store, User
from app.repositories.exceptions import DuplicateEntityError, EntityNotFoundError


class UserRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get_by_id(self, user_id: int) -> User | None:
        stmt = (
            select(User)
            .options(joinedload(User.assigned_store))
            .where(User.id == user_id)
        )
        return self.db.scalar(stmt)

    def get_by_email(self, email: str) -> User | None:
        stmt = (
            select(User)
            .options(joinedload(User.assigned_store))
            .where(User.email == email.lower().strip())
        )
        return self.db.scalar(stmt)

    def create_user(
        self,
        *,
        email: str,
        full_name: str,
        password_hash: str,
        role: str,
        assigned_store_id: int | None = None,
    ) -> User:
        normalized_email = email.lower().strip()
        if self.get_by_email(normalized_email) is not None:
            raise DuplicateEntityError(f"Email {normalized_email} is already registered")

        if assigned_store_id is not None:
            store = self.db.get(Store, assigned_store_id)
            if store is None:
                raise EntityNotFoundError(f"Assigned store {assigned_store_id} not found")

        user = User(
            email=normalized_email,
            full_name=full_name.strip(),
            password_hash=password_hash,
            role=role,
            assigned_store_id=assigned_store_id,
            is_active=True,
        )
        self.db.add(user)
        self.db.commit()
        self.db.refresh(user)
        return self.get_by_id(user.id) or user
