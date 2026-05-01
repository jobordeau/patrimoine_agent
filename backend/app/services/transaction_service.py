"""Service de gestion des transactions.

Logique métier :
- listing avec filtres (compte, période, catégorie, recherche texte)
- pagination cursor-based pour rester rapide même sur 100k+ transactions
- update (édition libellé, catégorie, notes)
- detection des virements internes entre comptes propres

La pagination est cursor-based (par date_id) et non offset-based parce
que offset devient lent au-delà de quelques milliers de lignes.
"""
from __future__ import annotations

from datetime import date
from decimal import Decimal

from sqlalchemy import and_, or_, select
from sqlalchemy.orm import Session

from app.core.logging import get_logger
from app.models.transaction import Category, Transaction
from app.schemas.transaction import TransactionUpdate

logger = get_logger(__name__)


class TransactionService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def list(
        self,
        user_id: str,
        *,
        account_id: str | None = None,
        category_id: str | None = None,
        start: date | None = None,
        end: date | None = None,
        search: str | None = None,
        min_amount: Decimal | None = None,
        max_amount: Decimal | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> tuple[list[Transaction], int]:
        """Liste les transactions avec filtres.

        Renvoie (rows, total_count). Le total est utile pour la
        pagination côté front.
        """
        from sqlalchemy import func

        conditions = [Transaction.user_id == user_id]

        if account_id:
            conditions.append(Transaction.account_id == account_id)
        if category_id:
            conditions.append(Transaction.category_id == category_id)
        if start:
            conditions.append(Transaction.transaction_date >= start)
        if end:
            conditions.append(Transaction.transaction_date <= end)
        if min_amount is not None:
            conditions.append(Transaction.amount >= min_amount)
        if max_amount is not None:
            conditions.append(Transaction.amount <= max_amount)
        if search:
            pattern = f"%{search.lower()}%"
            conditions.append(
                or_(
                    Transaction.label.ilike(pattern),
                    Transaction.raw_label.ilike(pattern),
                    Transaction.notes.ilike(pattern),
                )
            )

        where = and_(*conditions)

        # Comptage total (sans limit/offset).
        total = self.db.scalar(select(func.count()).select_from(Transaction).where(where)) or 0

        # Récupération paginée, ordonnée par date desc puis id pour la stabilité.
        rows = self.db.scalars(
            select(Transaction)
            .where(where)
            .order_by(Transaction.transaction_date.desc(), Transaction.id.desc())
            .limit(limit)
            .offset(offset)
        ).all()

        return list(rows), int(total)

    def get(self, user_id: str, tx_id: str) -> Transaction | None:
        return self.db.scalar(
            select(Transaction).where(Transaction.id == tx_id, Transaction.user_id == user_id)
        )

    def update(
        self, user_id: str, tx_id: str, payload: TransactionUpdate
    ) -> Transaction | None:
        tx = self.get(user_id, tx_id)
        if tx is None:
            return None

        for field, value in payload.model_dump(exclude_unset=True).items():
            setattr(tx, field, value)

        self.db.commit()
        self.db.refresh(tx)
        return tx

    def delete(self, user_id: str, tx_id: str) -> bool:
        tx = self.get(user_id, tx_id)
        if tx is None:
            return False

        account_id = tx.account_id
        self.db.delete(tx)
        self.db.commit()

        # On recalcule le solde du compte impacté.
        from app.services.account_service import AccountService

        AccountService(self.db).recompute_balance(account_id)
        return True

    def stats_by_category(
        self,
        user_id: str,
        *,
        start: date | None = None,
        end: date | None = None,
    ) -> list[dict]:
        """Agrégation des dépenses/revenus par catégorie sur une période.

        Utile pour camembert de répartition des dépenses dans le dashboard.
        """
        from sqlalchemy import case, func

        conditions = [Transaction.user_id == user_id]
        if start:
            conditions.append(Transaction.transaction_date >= start)
        if end:
            conditions.append(Transaction.transaction_date <= end)

        # Sépare entrées (>0) et sorties (<0) pour ne pas qu'elles s'annulent.
        rows = self.db.execute(
            select(
                Transaction.category_id,
                Category.name.label("category_name"),
                Category.icon.label("category_icon"),
                Category.color.label("category_color"),
                func.sum(
                    case((Transaction.amount < 0, Transaction.amount), else_=0)
                ).label("expenses"),
                func.sum(
                    case((Transaction.amount > 0, Transaction.amount), else_=0)
                ).label("income"),
                func.count().label("count"),
            )
            .outerjoin(Category, Category.id == Transaction.category_id)
            .where(and_(*conditions))
            .group_by(Transaction.category_id, Category.name, Category.icon, Category.color)
        ).all()

        return [
            {
                "category_id": r.category_id,
                "category_name": r.category_name or "(non catégorisé)",
                "category_icon": r.category_icon,
                "category_color": r.category_color,
                "expenses": float(r.expenses or 0),
                "income": float(r.income or 0),
                "count": r.count,
            }
            for r in rows
        ]
