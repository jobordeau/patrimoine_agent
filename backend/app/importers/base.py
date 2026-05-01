"""Interface de base pour les importateurs.

Tous les importateurs (CSV BoursoBank, CSV Revolut, OFX générique,
GoCardless plus tard) implémentent cette même interface. Ça permet à la
couche au-dessus (l'API d'import et le service de catégorisation) de
ne pas se soucier de la source.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import IO


@dataclass
class ParsedTransaction:
    """Transaction telle que parsée depuis une source externe.

    Pas encore persistée — c'est juste une structure de données. Le
    service d'import se chargera de la dédup et de l'insertion.
    """

    transaction_date: date
    booking_date: date | None
    amount: Decimal
    currency: str
    raw_label: str
    label: str
    external_id: str | None = None


@dataclass
class ImportResult:
    parsed: int           # nombre de lignes parsées
    inserted: int         # nouvelles transactions insérées
    skipped: int          # déjà présentes (dedup)
    errors: list[str]     # lignes en erreur


class BaseImporter(ABC):
    """Tout importateur fournit une méthode `parse` qui produit des
    ParsedTransaction à partir d'un flux."""

    name: str = "base"

    @abstractmethod
    def parse(self, stream: IO[bytes]) -> list[ParsedTransaction]:
        ...
