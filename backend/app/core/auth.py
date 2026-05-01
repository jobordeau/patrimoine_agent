"""Authentification — version minimaliste pour la phase 1.

Pour l'instant on a un seul utilisateur (toi). Plutôt que de coder
JWT + login + refresh tokens dès le jour 1, on a un user "default" créé
au démarrage et toutes les requêtes l'utilisent.

Phase 2 ou 3 : on remplace cette dépendance par un vrai JWT/biométrie.
La signature de la fonction reste la même donc rien ne casse en aval.
"""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.user import User


def get_current_user(db: Session) -> User:
    """Renvoie l'unique utilisateur de l'instance.

    Si la base est correctement initialisée par init_db.py, cet
    utilisateur existe. Sinon on lève une erreur explicite.
    """
    user = db.scalar(select(User).limit(1))
    if user is None:
        raise RuntimeError(
            "Aucun utilisateur en base. Lance `python -m app.scripts.init_db` d'abord."
        )
    return user
