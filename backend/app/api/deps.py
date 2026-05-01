"""Dépendances FastAPI partagées entre routes.

Rassemble ici tout ce qui est injecté par `Depends(...)` pour éviter la
duplication.
"""
from __future__ import annotations

from typing import Annotated

from fastapi import Depends
from sqlalchemy.orm import Session

from app.core.auth import get_current_user as _get_current_user
from app.db.session import get_db
from app.models.user import User


def current_user(db: Annotated[Session, Depends(get_db)]) -> User:
    return _get_current_user(db)


DbSession = Annotated[Session, Depends(get_db)]
CurrentUser = Annotated[User, Depends(current_user)]
