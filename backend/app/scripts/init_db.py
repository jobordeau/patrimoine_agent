"""Script d'initialisation de la base.

À lancer une seule fois au premier démarrage :
    python -m app.scripts.init_db

Crée :
- Toutes les tables (idempotent grâce à `checkfirst`).
- L'utilisateur par défaut (toi).
- Un jeu de catégories de base pour bien démarrer.

Si la DB existe déjà avec des tables, ne touche pas aux données
existantes.
"""
from __future__ import annotations

import sys

from argon2 import PasswordHasher
from sqlalchemy import select

# IMPORTANT : importer `app.models` enregistre toutes les tables auprès
# de Base.metadata. Sans cette import, create_all ne crée rien.
from app import models  # noqa: F401
from app.core.logging import get_logger, setup_logging
from app.db.session import Base, SessionLocal, get_engine
from app.models.transaction import Category
from app.models.user import User

setup_logging()
logger = get_logger(__name__)


# Catégories par défaut adaptées au contexte FR.
DEFAULT_CATEGORIES = [
    ("Alimentation", "🛒", "#22c55e"),
    ("Logement", "🏠", "#3b82f6"),
    ("Transport", "🚗", "#f59e0b"),
    ("Santé", "💊", "#ef4444"),
    ("Loisirs", "🎮", "#8b5cf6"),
    ("Restaurants", "🍽️", "#ec4899"),
    ("Abonnements", "📱", "#06b6d4"),
    ("Énergie & Eau", "💡", "#fbbf24"),
    ("Salaire", "💰", "#10b981"),
    ("Investissement", "📈", "#6366f1"),
    ("Virement interne", "🔄", "#94a3b8"),
    ("Impôts", "🏛️", "#dc2626"),
    ("Divers", "📦", "#64748b"),
]

DEFAULT_USER_EMAIL = "me@local"
DEFAULT_USER_NAME = "Moi"
DEFAULT_USER_PASSWORD = "change-me"  # mot de passe par défaut, à changer après init


def init_db() -> None:
    logger.info("Création des tables…")
    Base.metadata.create_all(get_engine(), checkfirst=True)

    with SessionLocal() as db:
        # Utilisateur par défaut
        user = db.scalar(select(User).where(User.email == DEFAULT_USER_EMAIL))
        if user is None:
            hasher = PasswordHasher()
            user = User(
                email=DEFAULT_USER_EMAIL,
                password_hash=hasher.hash(DEFAULT_USER_PASSWORD),
                display_name=DEFAULT_USER_NAME,
            )
            db.add(user)
            db.commit()
            db.refresh(user)
            logger.info("Utilisateur par défaut créé : %s", user.email)
        else:
            logger.info("Utilisateur par défaut déjà présent : %s", user.email)

        # Catégories par défaut
        existing_names = {
            c.name
            for c in db.scalars(select(Category).where(Category.user_id == user.id)).all()
        }
        added = 0
        for name, icon, color in DEFAULT_CATEGORIES:
            if name in existing_names:
                continue
            db.add(Category(user_id=user.id, name=name, icon=icon, color=color))
            added += 1
        if added:
            db.commit()
            logger.info("%d catégories par défaut ajoutées", added)
        else:
            logger.info("Catégories déjà présentes")

    logger.info("Init DB terminé ✓")


if __name__ == "__main__":
    try:
        init_db()
    except Exception as exc:  # noqa: BLE001
        logger.exception("Échec init DB")
        sys.exit(1)
