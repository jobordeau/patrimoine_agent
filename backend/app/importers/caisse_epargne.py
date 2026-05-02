"""Importateur CSV Caisse d'Épargne.

Format CE (export depuis l'espace client → Comptes → Téléchargement) :

Date de comptabilisation;Libelle simplifie;Libelle operation;Reference;
Informations complementaires;Type operation;Categorie;Sous categorie;
Debit;Credit;Date operation;Date de valeur;Pointage operation

Notes :
- Séparateur = `;`
- Encodage : UTF-8 (avec BOM) le plus souvent, Windows-1252 sur certaines régions.
- Décimales en virgule française : "-49,97".
- Dates en format FR : DD/MM/YYYY.
- Deux colonnes pour le montant : `Debit` (négatif ou vide) et `Credit`
  (positif ou vide). Une et une seule des deux est remplie par ligne.
- On prend `Date operation` comme date principale (la "vraie" date de
  l'achat pour les CB) et `Date de comptabilisation` va dans booking_date.
- Libellés : on combine `Libelle operation` (détaillé, source de vérité
  pour la catégorisation) et `Libelle simplifie` (clean pour affichage).
- On ignore volontairement les colonnes `Categorie` / `Sous categorie`
  fournies par CE : on a notre propre moteur, plus fin et personnalisable.
"""
from __future__ import annotations

import csv
import io
from datetime import datetime
from decimal import Decimal, InvalidOperation
from typing import IO

from app.core.logging import get_logger
from app.importers.base import BaseImporter, ParsedTransaction

logger = get_logger(__name__)


class CaisseEpargneCSVImporter(BaseImporter):
    name = "caisse_epargne_csv"

    DATE_OP = "Date operation"
    DATE_BOOK = "Date de comptabilisation"
    LABEL_RAW = "Libelle operation"
    LABEL_SIMPLE = "Libelle simplifie"
    DEBIT = "Debit"
    CREDIT = "Credit"
    REFERENCE = "Reference"

    @staticmethod
    def _parse_amount(raw: str) -> Decimal:
        """Convertit '-49,97' ou '+1,00' (format FR) en Decimal."""
        cleaned = raw.strip().replace(" ", "").replace("+", "").replace(",", ".")
        try:
            return Decimal(cleaned)
        except InvalidOperation as exc:
            raise ValueError(f"Montant invalide : {raw!r}") from exc

    @staticmethod
    def _parse_date(raw: str):
        """Parse DD/MM/YYYY."""
        return datetime.strptime(raw.strip(), "%d/%m/%Y").date()

    @staticmethod
    def _decode(raw: bytes) -> str:
        """La CE peut exporter en UTF-8 (BOM) ou Windows-1252 selon la région."""
        for enc in ("utf-8-sig", "utf-8", "cp1252", "latin-1"):
            try:
                return raw.decode(enc)
            except UnicodeDecodeError:
                continue
        raise ValueError("Impossible de décoder le fichier CSV Caisse d'Épargne")

    def parse(self, stream: IO[bytes]) -> list[ParsedTransaction]:
        text = self._decode(stream.read())
        reader = csv.DictReader(io.StringIO(text), delimiter=";")

        required = {self.DATE_OP, self.LABEL_RAW, self.DEBIT, self.CREDIT}
        if reader.fieldnames is None or not required.issubset(set(reader.fieldnames)):
            raise ValueError(
                f"CSV Caisse d'Épargne invalide : colonnes manquantes. "
                f"Attendu au minimum {required}, trouvé {reader.fieldnames}"
            )

        out: list[ParsedTransaction] = []
        for line_num, row in enumerate(reader, start=2):
            try:
                # Une seule des deux colonnes Debit/Credit est remplie.
                debit = (row.get(self.DEBIT) or "").strip()
                credit = (row.get(self.CREDIT) or "").strip()

                if debit:
                    amount = self._parse_amount(debit)
                elif credit:
                    amount = self._parse_amount(credit)
                else:
                    logger.warning("Ligne %d : ni débit ni crédit, ignorée", line_num)
                    continue

                tx_date = self._parse_date(row[self.DATE_OP])
                booking = (
                    self._parse_date(row[self.DATE_BOOK])
                    if row.get(self.DATE_BOOK)
                    else None
                )

                raw_label = (row.get(self.LABEL_RAW) or "").strip()
                simple_label = (row.get(self.LABEL_SIMPLE) or "").strip()
                # raw_label = pour la catégorisation et la dédup (le plus stable)
                # label = ce qu'on affiche, on prend le simplifié s'il existe
                label = simple_label or raw_label
                if not raw_label:
                    raw_label = label
                if not raw_label:
                    logger.warning("Ligne %d : libellés vides, ignorée", line_num)
                    continue

                external_id = (row.get(self.REFERENCE) or "").strip() or None

                out.append(
                    ParsedTransaction(
                        transaction_date=tx_date,
                        booking_date=booking,
                        amount=amount,
                        currency="EUR",
                        raw_label=raw_label,
                        label=label,
                        external_id=external_id,
                    )
                )
            except (ValueError, KeyError) as exc:
                logger.warning("Ligne CE %d ignorée (%s) : %s", line_num, exc, row)
                continue

        logger.info("Caisse d'Épargne CSV : %d transactions parsées", len(out))
        return out
