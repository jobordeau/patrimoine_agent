"""Modèles Transaction et Category.

Une Transaction représente un mouvement sur un compte : achat, virement,
salaire, intérêts, etc.

Choix de design importants :
- `amount` est signé : positif = entrée d'argent, négatif = sortie.
  Plus simple que d'avoir un champ `direction` séparé.
- `Decimal` plutôt que float, OBLIGATOIRE pour de l'argent : float
  introduit des erreurs d'arrondi inacceptables (0.1 + 0.2 != 0.3).
- Les transferts entre comptes propres sont gérés via `transfer_id` :
  deux transactions liées qui s'annulent au niveau patrimoine global.
- Hash de dédup pour éviter d'importer 2x le même CSV.
"""
from __future__ import annotations

from datetime import date
from decimal import Decimal

from sqlalchemy import Date, ForeignKey, Index, Numeric, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.mixins import IdMixin, TimestampMixin
from app.db.session import Base


class Category(IdMixin, TimestampMixin, Base):
    """Catégorie de transaction (Alimentation, Logement, Salaire…).

    Hiérarchique via `parent_id` : on peut avoir 'Alimentation' >
    'Restaurant' > 'Restaurant midi'. Un seul niveau suffit pour le MVP
    mais la structure le permet sans migration future.
    """

    __tablename__ = "categories"

    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    parent_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("categories.id", ondelete="SET NULL"), nullable=True
    )
    icon: Mapped[str | None] = mapped_column(String(50), nullable=True)
    color: Mapped[str | None] = mapped_column(String(7), nullable=True)  # hex #RRGGBB

    __table_args__ = (UniqueConstraint("user_id", "name", "parent_id", name="uq_category_name"),)


class Transaction(IdMixin, TimestampMixin, Base):
    __tablename__ = "transactions"

    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    account_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("accounts.id", ondelete="CASCADE"), nullable=False, index=True
    )

    # Date de l'opération telle que reportée par la banque.
    transaction_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)

    # Date de comptabilisation (peut différer pour CB notamment).
    booking_date: Mapped[date | None] = mapped_column(Date, nullable=True)

    # Montant signé : positif = entrée, négatif = sortie.
    amount: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="EUR")

    # Libellé brut tel qu'il vient de la banque (jamais modifié).
    raw_label: Mapped[str] = mapped_column(String(500), nullable=False)

    # Libellé "propre" affiché à l'utilisateur (peut être édité).
    label: Mapped[str] = mapped_column(String(500), nullable=False)

    category_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("categories.id", ondelete="SET NULL"), nullable=True, index=True
    )

    # Référence vers une autre transaction si c'est un transfert interne.
    # Les deux transactions du transfert pointent l'une vers l'autre.
    transfer_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("transactions.id", ondelete="SET NULL"), nullable=True
    )

    # Hash de dédup : SHA-256 de (account_id, date, amount, raw_label).
    # Permet d'éviter d'importer 2x le même CSV sans faire confiance à un
    # ID externe (les banques sont incohérentes là-dessus).
    dedup_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)

    # ID natif côté banque si disponible (Powens, GoCardless le fournissent).
    external_id: Mapped[str | None] = mapped_column(String(255), nullable=True, index=True)

    notes: Mapped[str | None] = mapped_column(String(1000), nullable=True)

    # Relations
    account: Mapped["Account"] = relationship(  # noqa: F821
        "Account", back_populates="transactions"
    )
    category: Mapped[Category | None] = relationship("Category")

    __table_args__ = (
        # Pas deux fois la même transaction sur le même compte.
        UniqueConstraint("account_id", "dedup_hash", name="uq_tx_dedup"),
        # Index composite pour les requêtes "transactions d'un compte sur une période".
        Index("ix_tx_account_date", "account_id", "transaction_date"),
    )
