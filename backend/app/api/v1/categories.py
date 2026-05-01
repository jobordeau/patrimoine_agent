"""Routes API : /api/v1/categories."""
from __future__ import annotations

from fastapi import APIRouter, HTTPException, status

from app.api.deps import CurrentUser, DbSession
from app.schemas.transaction import CategoryCreate, CategoryRead
from app.services.category_service import CategoryService

router = APIRouter(prefix="/categories", tags=["categories"])


@router.get("", response_model=list[CategoryRead])
def list_categories(db: DbSession, user: CurrentUser) -> list[CategoryRead]:
    return [CategoryRead.model_validate(c) for c in CategoryService(db).list_for_user(user.id)]


@router.post("", response_model=CategoryRead, status_code=status.HTTP_201_CREATED)
def create_category(
    payload: CategoryCreate, db: DbSession, user: CurrentUser
) -> CategoryRead:
    return CategoryRead.model_validate(CategoryService(db).create(user.id, payload))


@router.delete("/{category_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_category(category_id: str, db: DbSession, user: CurrentUser) -> None:
    if not CategoryService(db).delete(user.id, category_id):
        raise HTTPException(status_code=404, detail="Catégorie introuvable")
