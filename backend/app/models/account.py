"""Modèle Account — un Account représente n'importe quel "support" qui
détient de la valeur : compte courant, livret, PEA, wallet crypto, bien
immobilier, prêt (avec valeur négative), etc.

Choix de design : table unique avec un champ `kind` plutôt qu'une table
par type. C'est volontaire :
- la majorité des opérations (calcul du net, graphes d'évolution) sont
  agnostiques au type d'asset ;
- les spécificités (taux d'un livret, ISIN d'une position PEA) vont
  dans des tables séparées liées par foreign key (positions, loan_terms,
  property_details, etc.) qu'on ajoutera au fur et à mesure.

Ça évite la complexité prématurée et reste évolutif.
"""
from __future__ import annotations

import enum
from decimal import Decimal

from sqlalchemy import Boolean, Enum, ForeignKey, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.mixins import IdMixin, TimestampMixin
from app.db.session import Base


class AccountKind(str, enum.Enum):
    """Types de compte / support patrimonial."""

    CHECKING = "checking"          # Compte courant
    SAVINGS = "savings"            # Livret A, LDDS, LEP, etc.
    PEA = "pea"                    # Plan d'Épargne en Actions
    PEA_PME = "pea_pme"
    CTO = "cto"                    # Compte-titres ordinaire
    LIFE_INSURANCE = "life_insurance"  # Assurance-vie
    PER = "per"                    # Plan Épargne Retraite
    CRYPTO = "crypto"              # Wallet ou compte exchange
    REAL_ESTATE = "real_estate"    # Bien immobilier
    LOAN = "loan"                  # Prêt (solde négatif)
    OTHER = "other"


class Account(IdMixin, TimestampMixin, Base):
    __tablename__ = "accounts"

    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )

    name: Mapped[str] = mapped_column(String(200), nullable=False)
    kind: Mapped[AccountKind] = mapped_column(Enum(AccountKind), nullable=False, index=True)

    # Établissement (BoursoBank, Revolut, Caisse d'Épargne, Binance, etc.)
    institution: Mapped[str | None] = mapped_column(String(100), nullable=True)

    # Identifiant côté banque (IBAN, numéro de compte, adresse wallet…).
    # Optionnel et stocké brut ; à minima on ne l'expose jamais en clair côté UI.
    external_id: Mapped[str | None] = mapped_column(String(255), nullable=True, index=True)

    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="EUR")

    # Solde courant en cache. La source de vérité reste la somme des
    # transactions, mais on cache le solde pour des dashboards rapides.
    # Recalculé après chaque import / modification.
    current_balance: Mapped[Decimal] = mapped_column(
        Numeric(18, 4), nullable=False, default=Decimal("0")
    )

    # Inactif = exclu des dashboards mais conservé pour l'historique.
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    # Inclure dans le calcul du patrimoine net (false pour comptes pro, etc.).
    include_in_net_worth: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    notes: Mapped[str | None] = mapped_column(String(1000), nullable=True)

    # Relations
    transactions: Mapped[list["Transaction"]] = relationship(  # noqa: F821
        "Transaction", back_populates="account", cascade="all, delete-orphan"
    )
