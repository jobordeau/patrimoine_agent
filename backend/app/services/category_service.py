"""Service de gestion des catégories."""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.transaction import Category
from app.schemas.transaction import CategoryCreate


class CategoryService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def list_for_user(self, user_id: str) -> list[Category]:
        return list(
            self.db.scalars(
                select(Category).where(Category.user_id == user_id).order_by(Category.name)
            ).all()
        )

    def get(self, user_id: str, category_id: str) -> Category | None:
        return self.db.scalar(
            select(Category).where(Category.id == category_id, Category.user_id == user_id)
        )

    def create(self, user_id: str, payload: CategoryCreate) -> Category:
        cat = Category(
            user_id=user_id,
            name=payload.name,
            parent_id=payload.parent_id,
            icon=payload.icon,
            color=payload.color,
        )
        self.db.add(cat)
        self.db.commit()
        self.db.refresh(cat)
        return cat

    def delete(self, user_id: str, category_id: str) -> bool:
        cat = self.get(user_id, category_id)
        if cat is None:
            return False
        self.db.delete(cat)
        self.db.commit()
        return True
