"""BalanceSnapshot — photo du solde d'un compte à une date donnée.

Utilité : tracer l'évolution du patrimoine dans le temps, y compris
pour des assets qui ne génèrent pas de transactions (ex : une crypto qui
fluctue, un bien immo qu'on revalorise, intérêts d'un livret consolidés
en fin d'année).

Pour les comptes courants alimentés par transactions, on peut
reconstruire l'historique en cumulant — mais avoir des snapshots
explicites simplifie énormément les graphes et permet de fixer les
valeurs de marché (cours actions, prix immo) à une date.

Convention : on stocke un snapshot par compte et par jour max
(uniqueness sur (account_id, snapshot_date)). Si plusieurs imports le
même jour, on garde le dernier.
"""
from __future__ import annotations

from datetime import date
from decimal import Decimal

from sqlalchemy import Date, ForeignKey, Numeric, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.mixins import IdMixin, TimestampMixin
from app.db.session import Base


class BalanceSnapshot(IdMixin, TimestampMixin, Base):
    __tablename__ = "balance_snapshots"

    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    account_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("accounts.id", ondelete="CASCADE"), nullable=False, index=True
    )

    snapshot_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    balance: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="EUR")

    # Origine : "import_csv", "manual", "computed", "gocardless", "market_data"…
    source: Mapped[str] = mapped_column(String(50), nullable=False, default="manual")

    __table_args__ = (
        UniqueConstraint("account_id", "snapshot_date", name="uq_snapshot_account_date"),
    )
