"""Service de calcul du patrimoine net.

C'est le cœur du dashboard. Deux fonctions principales :
- `current_snapshot` : photo à l'instant T, ventilée par compte et par
  type d'asset.
- `history` : série temporelle reconstruite à partir des
  BalanceSnapshot (sources autoritatives) avec interpolation forward-fill
  sur les jours sans snapshot.

Choix d'implémentation : on utilise Polars pour la reconstruction
d'historique. C'est rapide même sur 10 ans de données quotidiennes,
l'API est plus propre que pandas, et c'est dans la stack data engineer.
"""
from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

import polars as pl
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.logging import get_logger
from app.models.account import Account
from app.models.balance_snapshot import BalanceSnapshot
from app.schemas.dashboard import (
    AccountBreakdown,
    KindBreakdown,
    NetWorthHistory,
    NetWorthHistoryPoint,
    NetWorthSnapshot,
)
from app.services.account_service import AccountService

logger = get_logger(__name__)


class NetWorthService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def current_snapshot(self, user_id: str, currency: str = "EUR") -> NetWorthSnapshot:
        """Calcule le patrimoine actuel, ventilé.

        TODO multi-devise : pour l'instant on assume tout en EUR. Quand
        on ajoutera USD/GBP/etc., il faudra convertir via les taux du
        jour avant agrégation.
        """
        accounts = (
            self.db.scalars(
                select(Account).where(
                    Account.user_id == user_id,
                    Account.is_active.is_(True),
                    Account.include_in_net_worth.is_(True),
                )
            )
            .all()
        )

        total_assets = Decimal("0")
        total_liabilities = Decimal("0")

        for account in accounts:
            balance = account.current_balance
            if AccountService.is_liability(account.kind):
                # Pour un prêt, on stocke le capital restant dû en valeur
                # positive ; on le compte comme passif dans le calcul net.
                total_liabilities += abs(balance)
            else:
                total_assets += balance

        net_worth = total_assets - total_liabilities

        # Détail par compte
        by_account: list[AccountBreakdown] = []
        for account in accounts:
            balance = account.current_balance
            signed = -abs(balance) if AccountService.is_liability(account.kind) else balance
            pct = float(signed / net_worth * 100) if net_worth != 0 else 0.0
            by_account.append(
                AccountBreakdown(
                    account_id=account.id,
                    account_name=account.name,
                    kind=account.kind,
                    institution=account.institution,
                    balance=signed,
                    currency=account.currency,
                    pct_of_total=round(pct, 2),
                )
            )

        # Agrégation par type
        kind_totals: dict = {}
        for account in accounts:
            balance = account.current_balance
            signed = -abs(balance) if AccountService.is_liability(account.kind) else balance
            entry = kind_totals.setdefault(account.kind, {"total": Decimal("0"), "count": 0})
            entry["total"] += signed
            entry["count"] += 1

        by_kind = [
            KindBreakdown(
                kind=kind,
                total=data["total"],
                pct_of_total=round(
                    float(data["total"] / net_worth * 100) if net_worth != 0 else 0.0, 2
                ),
                accounts_count=data["count"],
            )
            for kind, data in kind_totals.items()
        ]
        by_kind.sort(key=lambda k: k.total, reverse=True)

        return NetWorthSnapshot(
            as_of=date.today(),
            total_assets=total_assets,
            total_liabilities=total_liabilities,
            net_worth=net_worth,
            currency=currency,
            by_account=by_account,
            by_kind=by_kind,
        )

    def history(
        self,
        user_id: str,
        start: date | None = None,
        end: date | None = None,
        currency: str = "EUR",
    ) -> NetWorthHistory:
        """Reconstruit la série temporelle du patrimoine net.

        Algo :
        1. On charge tous les snapshots des comptes inclus.
        2. Pour chaque compte, on construit une série journalière par
           forward-fill (entre deux snapshots, on propage la dernière valeur).
        3. On somme par jour, en signant les passifs.
        """
        end = end or date.today()
        start = start or (end - timedelta(days=365))

        accounts = (
            self.db.scalars(
                select(Account).where(
                    Account.user_id == user_id,
                    Account.include_in_net_worth.is_(True),
                )
            )
            .all()
        )
        if not accounts:
            return NetWorthHistory(currency=currency, points=[])

        account_ids = [a.id for a in accounts]
        is_liability_map = {a.id: AccountService.is_liability(a.kind) for a in accounts}

        snapshots = self.db.scalars(
            select(BalanceSnapshot).where(
                BalanceSnapshot.user_id == user_id,
                BalanceSnapshot.account_id.in_(account_ids),
                BalanceSnapshot.snapshot_date <= end,
            )
        ).all()
        if not snapshots:
            return NetWorthHistory(currency=currency, points=[])

        # On construit un DataFrame Polars pour faire le forward-fill efficacement.
        df = pl.DataFrame(
            {
                "account_id": [s.account_id for s in snapshots],
                "date": [s.snapshot_date for s in snapshots],
                "balance": [float(s.balance) for s in snapshots],
            }
        )

        # Pivot : une colonne par compte, indexé par date.
        # Garde la dernière valeur si plusieurs snapshots le même jour
        # (peut arriver si import puis correction manuelle).
        pivot = (
            df.sort("date")
            .group_by(["account_id", "date"])
            .agg(pl.col("balance").last())
            .pivot(values="balance", index="date", on="account_id")
            .sort("date")
        )

        # Étend la grille de dates jusqu'à `end` même si aucun snapshot ce jour-là.
        all_dates = pl.DataFrame(
            {"date": pl.date_range(pivot["date"].min(), end, interval="1d", eager=True)}
        )
        pivot = all_dates.join(pivot, on="date", how="left").sort("date")

        # Forward-fill : une fois qu'un compte a un solde connu, on le
        # propage tant qu'on n'a pas de nouvelle valeur.
        pivot = pivot.with_columns(
            [pl.col(c).forward_fill() for c in pivot.columns if c != "date"]
        ).fill_null(0.0)

        # On filtre sur la fenêtre demandée maintenant que le forward-fill est fait.
        pivot = pivot.filter(pl.col("date") >= start)

        # Calcul du patrimoine net par ligne.
        points: list[NetWorthHistoryPoint] = []
        for row in pivot.iter_rows(named=True):
            d = row["date"]
            assets = Decimal("0")
            liabilities = Decimal("0")
            for acc_id in account_ids:
                val = row.get(acc_id, 0.0) or 0.0
                bal = Decimal(str(val))
                if is_liability_map[acc_id]:
                    liabilities += abs(bal)
                else:
                    assets += bal
            points.append(
                NetWorthHistoryPoint(
                    date=d,
                    net_worth=assets - liabilities,
                    total_assets=assets,
                    total_liabilities=liabilities,
                )
            )

        return NetWorthHistory(currency=currency, points=points)
