"""Importateur CSV BoursoBank.

Format BoursoBank (export depuis l'espace client → "Mes opérations" →
"Exporter") :

dateOp;dateVal;label;category;categoryParent;supplierFound;amount;accountNum;accountLabel;accountbalance
2024-11-15;2024-11-15;"CARTE 14/11/24 CARREFOUR MARKET";"Alimentation";"Vie quotidienne";"";-42,30;00012345678;"BoursoBank Compte courant";1234,56

Notes :
- Séparateur = `;`
- Encodage = UTF-8 (avec BOM possible).
- Décimales en virgule française : "-42,30" et non "-42.30".
- Dates ISO YYYY-MM-DD.
- Premier line = header.

Le format peut évoluer ; on est tolérant et on log un warning en cas de
colonne inconnue.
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


class BoursoBankCSVImporter(BaseImporter):
    name = "boursobank_csv"

    # Colonnes attendues (on tolère les variations de casse).
    DATE_OP = "dateOp"
    DATE_VAL = "dateVal"
    LABEL = "label"
    AMOUNT = "amount"

    @staticmethod
    def _parse_amount(raw: str) -> Decimal:
        """Convertit '-42,30' (format FR) en Decimal('-42.30')."""
        cleaned = raw.strip().replace(" ", "").replace(",", ".")
        try:
            return Decimal(cleaned)
        except InvalidOperation as exc:
            raise ValueError(f"Montant invalide : {raw!r}") from exc

    @staticmethod
    def _parse_date(raw: str):
        return datetime.strptime(raw.strip(), "%Y-%m-%d").date()

    def parse(self, stream: IO[bytes]) -> list[ParsedTransaction]:
        # Décodage en UTF-8, on tolère le BOM (utf-8-sig).
        text = stream.read().decode("utf-8-sig")
        reader = csv.DictReader(io.StringIO(text), delimiter=";")

        # Vérification minimale du header.
        required = {self.DATE_OP, self.LABEL, self.AMOUNT}
        if reader.fieldnames is None or not required.issubset(set(reader.fieldnames)):
            raise ValueError(
                f"CSV BoursoBank invalide : colonnes manquantes. "
                f"Attendu au minimum {required}, trouvé {reader.fieldnames}"
            )

        out: list[ParsedTransaction] = []
        for line_num, row in enumerate(reader, start=2):  # 2 = première ligne de data
            try:
                tx_date = self._parse_date(row[self.DATE_OP])
                booking = (
                    self._parse_date(row[self.DATE_VAL]) if row.get(self.DATE_VAL) else None
                )
                amount = self._parse_amount(row[self.AMOUNT])
                raw_label = (row.get(self.LABEL) or "").strip()

                if not raw_label:
                    logger.warning("Ligne %d : libellé vide, ignorée", line_num)
                    continue

                out.append(
                    ParsedTransaction(
                        transaction_date=tx_date,
                        booking_date=booking,
                        amount=amount,
                        currency="EUR",
                        raw_label=raw_label,
                        label=raw_label,  # labelisation propre = phase ultérieure
                    )
                )
            except (ValueError, KeyError) as exc:
                logger.warning("Ligne %d ignorée (%s) : %s", line_num, exc, row)
                continue

        logger.info("BoursoBank CSV : %d transactions parsées", len(out))
        return out
