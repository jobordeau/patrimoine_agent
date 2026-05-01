"""Service de gestion des comptes.

Logique métier pure, sans dépendance FastAPI : peut être réutilisée
depuis l'API REST, le mode agent IA, des scripts CLI, des tests.

C'est le pattern hexagonal allégé : `service` = use cases applicatifs,
`models` = entités persistées, `api` = couche transport.
"""
from __future__ import annotations

from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.logging import get_logger
from app.models.account import Account, AccountKind
from app.models.balance_snapshot import BalanceSnapshot
from app.schemas.account import AccountCreate, AccountUpdate

logger = get_logger(__name__)


class AccountService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def list_for_user(self, user_id: str, *, only_active: bool = True) -> list[Account]:
        stmt = select(Account).where(Account.user_id == user_id)
        if only_active:
            stmt = stmt.where(Account.is_active.is_(True))
        return list(self.db.scalars(stmt).all())

    def get(self, user_id: str, account_id: str) -> Account | None:
        stmt = select(Account).where(Account.id == account_id, Account.user_id == user_id)
        return self.db.scalars(stmt).one_or_none()

    def create(self, user_id: str, payload: AccountCreate) -> Account:
        account = Account(
            user_id=user_id,
            name=payload.name,
            kind=payload.kind,
            institution=payload.institution,
            external_id=payload.external_id,
            currency=payload.currency,
            current_balance=payload.initial_balance,
            is_active=payload.is_active,
            include_in_net_worth=payload.include_in_net_worth,
            notes=payload.notes,
        )
        self.db.add(account)
        self.db.flush()  # pour obtenir account.id

        # On crée un snapshot initial si un solde initial est fourni : ça permet
        # de bien tracer la création dans l'historique du patrimoine.
        if payload.initial_balance != 0:
            from datetime import date

            snapshot = BalanceSnapshot(
                user_id=user_id,
                account_id=account.id,
                snapshot_date=date.today(),
                balance=payload.initial_balance,
                currency=payload.currency,
                source="manual",
            )
            self.db.add(snapshot)

        self.db.commit()
        self.db.refresh(account)
        logger.info("Compte créé : %s (%s)", account.name, account.kind.value)
        return account

    def update(self, user_id: str, account_id: str, payload: AccountUpdate) -> Account | None:
        account = self.get(user_id, account_id)
        if account is None:
            return None

        # On n'applique que les champs explicitement fournis (les None
        # signifient "pas touché", pas "mettre à null").
        for field, value in payload.model_dump(exclude_unset=True).items():
            setattr(account, field, value)

        self.db.commit()
        self.db.refresh(account)
        return account

    def delete(self, user_id: str, account_id: str) -> bool:
        account = self.get(user_id, account_id)
        if account is None:
            return False
        self.db.delete(account)
        self.db.commit()
        return True

    def recompute_balance(self, account_id: str) -> Decimal:
        """Recalcule le solde courant à partir de la somme des transactions.

        À appeler après un import ou une modification de transaction.
        Le solde stocké dans `current_balance` n'est qu'un cache.
        """
        from sqlalchemy import func

        from app.models.transaction import Transaction

        result = self.db.scalar(
            select(func.coalesce(func.sum(Transaction.amount), 0)).where(
                Transaction.account_id == account_id
            )
        )
        # SQLAlchemy peut renvoyer un int 0 si pas de tx, ou un Decimal sinon.
        balance = Decimal(str(result)) if result is not None else Decimal("0")

        account = self.db.get(Account, account_id)
        if account is not None:
            account.current_balance = balance
            self.db.commit()
        return balance

    @staticmethod
    def is_liability(kind: AccountKind) -> bool:
        """Un prêt est un passif : son solde est compté en négatif dans le patrimoine."""
        return kind == AccountKind.LOAN
