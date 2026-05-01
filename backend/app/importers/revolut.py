"""Importateur CSV Revolut.

Format Revolut (export depuis l'app : Comptes → ⋮ → Relevé →
Excel/CSV) :

Type,Product,Started Date,Completed Date,Description,Amount,Fee,Currency,State,Balance
CARD_PAYMENT,Current,2024-11-15 12:34:56,2024-11-15 12:35:00,Carrefour,-42.30,0.00,EUR,COMPLETED,1234.56
TOPUP,Current,2024-11-14 09:00:00,2024-11-14 09:00:05,Apple Pay Top-Up,100.00,0.00,EUR,COMPLETED,1276.86

Notes :
- Séparateur = `,` (CSV anglo-saxon)
- Décimales en point.
- Datetime ISO avec heures.
- Multi-devise possible : la colonne Currency indique la devise.
- On ignore les transactions non `COMPLETED` (REVERTED, PENDING, etc.).
- On déduit les frais (`Fee`) du montant si présents.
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


class RevolutCSVImporter(BaseImporter):
    name = "revolut_csv"

    @staticmethod
    def _parse_amount(raw: str) -> Decimal:
        try:
            return Decimal(raw.strip())
        except (InvalidOperation, AttributeError) as exc:
            raise ValueError(f"Montant invalide : {raw!r}") from exc

    @staticmethod
    def _parse_datetime(raw: str):
        # Tolère avec ou sans secondes, avec ou sans timezone.
        for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d"):
            try:
                return datetime.strptime(raw.strip(), fmt).date()
            except ValueError:
                continue
        raise ValueError(f"Date invalide : {raw!r}")

    def parse(self, stream: IO[bytes]) -> list[ParsedTransaction]:
        text = stream.read().decode("utf-8-sig")
        reader = csv.DictReader(io.StringIO(text))

        required = {"Type", "Started Date", "Description", "Amount", "Currency", "State"}
        if reader.fieldnames is None or not required.issubset(set(reader.fieldnames)):
            raise ValueError(
                f"CSV Revolut invalide : colonnes manquantes. "
                f"Attendu au minimum {required}, trouvé {reader.fieldnames}"
            )

        out: list[ParsedTransaction] = []
        for line_num, row in enumerate(reader, start=2):
            try:
                # Skip transactions non finalisées.
                if (row.get("State") or "").upper() != "COMPLETED":
                    continue

                tx_date = self._parse_datetime(row["Started Date"])
                completed = (
                    self._parse_datetime(row["Completed Date"])
                    if row.get("Completed Date")
                    else None
                )
                amount = self._parse_amount(row["Amount"])
                fee = self._parse_amount(row["Fee"]) if row.get("Fee") else Decimal("0")

                # Les frais sont prélevés en plus du montant : on les ajoute
                # pour que le solde reflète la réalité bancaire.
                if fee != 0:
                    amount = amount - abs(fee)

                description = (row.get("Description") or "").strip() or "(sans libellé)"
                tx_type = (row.get("Type") or "").strip()
                # On préfixe le type Revolut au libellé pour garder le contexte
                # (ex: "TRANSFER", "EXCHANGE", "ATM", "CARD_PAYMENT").
                raw_label = f"[{tx_type}] {description}" if tx_type else description

                currency = (row.get("Currency") or "EUR").strip().upper()

                out.append(
                    ParsedTransaction(
                        transaction_date=tx_date,
                        booking_date=completed,
                        amount=amount,
                        currency=currency,
                        raw_label=raw_label,
                        label=description,  # propre = sans le tag de type
                    )
                )
            except (ValueError, KeyError) as exc:
                logger.warning("Ligne Revolut %d ignorée (%s) : %s", line_num, exc, row)
                continue

        logger.info("Revolut CSV : %d transactions parsées", len(out))
        return out
