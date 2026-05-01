"""Service de catégorisation automatique.

Approche : règles regex sur le libellé brut. Simple, rapide,
déterministe, débuggable. Tu peux ajouter / modifier des règles à la
volée et re-catégoriser tout l'historique en quelques secondes.

Quand on ajoutera l'agent IA, il pourra :
- proposer de nouvelles règles à partir de tes corrections manuelles
- catégoriser les cas restants par sémantique (ex : "Boulangerie du
  Marché" sans nom de chaîne connue)

Le service ne touche PAS aux transactions déjà catégorisées par
l'utilisateur — on respecte les corrections manuelles.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.logging import get_logger
from app.models.transaction import Category, Transaction
from app.services.categorization_rules import DEFAULT_RULES

logger = get_logger(__name__)


@dataclass
class CategorizationResult:
    examined: int
    categorized: int
    already_categorized: int
    unmatched: int


class CategorizationService:
    def __init__(self, db: Session) -> None:
        self.db = db
        # Compile les regex une fois pour de bonnes perfs sur de gros batchs.
        self._compiled: list[tuple[str, list[re.Pattern]]] = [
            (cat_name, [re.compile(p, re.IGNORECASE) for p in patterns])
            for cat_name, patterns in DEFAULT_RULES
        ]

    def find_category_name(self, raw_label: str) -> str | None:
        """Renvoie le nom de catégorie pour un libellé, ou None si rien ne match."""
        for cat_name, patterns in self._compiled:
            for pattern in patterns:
                if pattern.search(raw_label):
                    return cat_name
        return None

    def categorize_user_transactions(
        self,
        user_id: str,
        *,
        only_uncategorized: bool = True,
    ) -> CategorizationResult:
        """Applique les règles à toutes les transactions d'un utilisateur.

        - `only_uncategorized=True` (défaut) : ne touche pas aux tx déjà
          catégorisées (manuellement ou non).
        - `only_uncategorized=False` : recatégorise tout (utile après
          modification du jeu de règles).
        """
        # Map nom → id pour les catégories de cet utilisateur.
        cat_by_name = {
            c.name: c
            for c in self.db.scalars(select(Category).where(Category.user_id == user_id)).all()
        }

        stmt = select(Transaction).where(Transaction.user_id == user_id)
        if only_uncategorized:
            stmt = stmt.where(Transaction.category_id.is_(None))

        transactions = self.db.scalars(stmt).all()

        categorized = 0
        already = 0
        unmatched = 0

        for tx in transactions:
            if tx.category_id is not None and only_uncategorized:
                already += 1
                continue

            cat_name = self.find_category_name(tx.raw_label)
            if cat_name is None:
                unmatched += 1
                continue

            category = cat_by_name.get(cat_name)
            if category is None:
                # Catégorie pas encore créée pour cet user, on la crée.
                category = Category(user_id=user_id, name=cat_name)
                self.db.add(category)
                self.db.flush()
                cat_by_name[cat_name] = category

            tx.category_id = category.id
            categorized += 1

        if categorized:
            self.db.commit()

        logger.info(
            "Catégorisation : %d examinées, %d catégorisées, %d déjà, %d sans match",
            len(transactions),
            categorized,
            already,
            unmatched,
        )
        return CategorizationResult(
            examined=len(transactions),
            categorized=categorized,
            already_categorized=already,
            unmatched=unmatched,
        )
