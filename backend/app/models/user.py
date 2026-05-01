"""Modèle utilisateur.

Multi-utilisateur ready dès le jour 1 : tous les autres modèles ont un
user_id. Pour ton usage perso tu n'auras qu'un user, mais si tu pivotes
en SaaS plus tard tu ne réécris pas la couche données.
"""
from __future__ import annotations

from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.mixins import IdMixin, TimestampMixin
from app.db.session import Base


class User(IdMixin, TimestampMixin, Base):
    __tablename__ = "users"

    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    display_name: Mapped[str] = mapped_column(String(100), nullable=False)
