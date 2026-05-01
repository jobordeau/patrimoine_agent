"""Service d'import de transactions.

Responsabilités :
1. Recevoir des `ParsedTransaction` (peu importe la source).
2. Calculer un hash de dédup déterministe.
3. Insérer en base sans doublons.
4. Recalculer le solde du compte.
5. Créer un BalanceSnapshot pour la date la plus récente importée.

Le hash de dédup est SHA-256 de (account_id | date | amount | raw_label).
Volontairement simple : si tu ré-importes le même CSV 10 fois, tu n'as
pas de doublons. Si la banque modifie un libellé entre deux exports, on
risque un doublon — mais c'est rarissime en pratique.
"""
from __future__ import annotations

import hashlib
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.logging import get_logger
from app.importers.base import ImportResult, ParsedTransaction
from app.models.balance_snapshot import BalanceSnapshot
from app.models.transaction import Transaction
from app.services.account_service import AccountService

logger = get_logger(__name__)


class ImportService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.accounts = AccountService(db)

    @staticmethod
    def _compute_dedup_hash(account_id: str, parsed: ParsedTransaction) -> str:
        payload = (
            f"{account_id}|{parsed.transaction_date.isoformat()}|"
            f"{parsed.amount}|{parsed.raw_label}"
        )
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()

    def import_transactions(
        self,
        user_id: str,
        account_id: str,
        parsed_transactions: list[ParsedTransaction],
    ) -> ImportResult:
        """Persiste une liste de transactions parsées.

        - Dédup via hash déterministe.
        - Recalcul du solde une seule fois à la fin.
        - Création d'un snapshot pour la date la plus récente.
        """
        account = self.accounts.get(user_id, account_id)
        if account is None:
            raise ValueError(f"Compte {account_id} introuvable pour cet utilisateur")

        inserted = 0
        skipped = 0
        errors: list[str] = []

        # On charge les hashes existants en une seule requête plutôt que de
        # faire un SELECT par transaction. Sur 10000 lignes ça change tout.
        existing_hashes = set(
            self.db.scalars(
                select(Transaction.dedup_hash).where(Transaction.account_id == account_id)
            ).all()
        )

        max_date: date | None = None

        for parsed in parsed_transactions:
            try:
                h = self._compute_dedup_hash(account_id, parsed)
                if h in existing_hashes:
                    skipped += 1
                    continue

                tx = Transaction(
                    user_id=user_id,
                    account_id=account_id,
                    transaction_date=parsed.transaction_date,
                    booking_date=parsed.booking_date,
                    amount=parsed.amount,
                    currency=parsed.currency,
                    raw_label=parsed.raw_label,
                    label=parsed.label,
                    external_id=parsed.external_id,
                    dedup_hash=h,
                )
                self.db.add(tx)
                existing_hashes.add(h)  # évite les doublons dans le même batch
                inserted += 1

                if max_date is None or parsed.transaction_date > max_date:
                    max_date = parsed.transaction_date
            except Exception as exc:  # noqa: BLE001
                errors.append(f"{parsed.raw_label} : {exc}")
                logger.exception("Erreur d'import sur tx")

        if inserted > 0:
            self.db.commit()
            new_balance = self.accounts.recompute_balance(account_id)

            # Snapshot pour la date la plus récente importée.
            if max_date is not None:
                self._upsert_snapshot(
                    user_id=user_id,
                    account_id=account_id,
                    snapshot_date=max_date,
                    balance=new_balance,
                    currency=account.currency,
                    source="import_csv",
                )

            # Catégorisation automatique des nouvelles transactions.
            # On ne touche qu'aux non-catégorisées pour ne pas écraser
            # les corrections manuelles de l'utilisateur.
            from app.services.categorization_service import CategorizationService

            CategorizationService(self.db).categorize_user_transactions(
                user_id, only_uncategorized=True
            )

        return ImportResult(
            parsed=len(parsed_transactions),
            inserted=inserted,
            skipped=skipped,
            errors=errors,
        )

    def _upsert_snapshot(
        self,
        *,
        user_id: str,
        account_id: str,
        snapshot_date: date,
        balance,
        currency: str,
        source: str,
    ) -> None:
        existing = self.db.scalar(
            select(BalanceSnapshot).where(
                BalanceSnapshot.account_id == account_id,
                BalanceSnapshot.snapshot_date == snapshot_date,
            )
        )
        if existing is not None:
            existing.balance = balance
            existing.source = source
        else:
            self.db.add(
                BalanceSnapshot(
                    user_id=user_id,
                    account_id=account_id,
                    snapshot_date=snapshot_date,
                    balance=balance,
                    currency=currency,
                    source=source,
                )
            )
        self.db.commit()
