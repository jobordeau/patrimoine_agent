"""Importateur OFX générique.

OFX (Open Financial Exchange) est un format standard supporté par
quasi toutes les banques européennes et US. Pratique car :
- Mêmes données qu'un CSV mais structuré (XML/SGML).
- Inclut un identifiant unique par transaction (FITID), parfait pour la
  dédup côté banque.
- Fonctionne pour BoursoBank, Caisse d'Épargne, Crédit Agricole, BNP, etc.

Pour la phase 1 on garde un parser simple maison (pas de dépendance à
ofxparse qui est vieille). Si le besoin grandit on remplacera.
"""
from __future__ import annotations

import re
from datetime import datetime
from decimal import Decimal
from typing import IO

from app.core.logging import get_logger
from app.importers.base import BaseImporter, ParsedTransaction

logger = get_logger(__name__)


# Regex simples pour extraire les blocs <STMTTRN>…</STMTTRN> et leurs
# champs. OFX 1.x est SGML (pas vraiment du XML), du regex suffit pour
# parser. OFX 2.x est du XML strict — le même regex marche aussi.
_TX_BLOCK = re.compile(r"<STMTTRN>(.*?)</STMTTRN>", re.DOTALL | re.IGNORECASE)
_FIELD = re.compile(r"<([A-Z]+)>([^<\r\n]+)", re.IGNORECASE)


class OFXImporter(BaseImporter):
    name = "ofx"

    @staticmethod
    def _parse_ofx_date(raw: str):
        """OFX dates : YYYYMMDD ou YYYYMMDDHHMMSS, parfois avec timezone."""
        raw = raw.strip().split("[")[0]  # retire la timezone éventuelle "[+1:CET]"
        for fmt in ("%Y%m%d%H%M%S", "%Y%m%d"):
            try:
                return datetime.strptime(raw[: len(fmt.replace("%", ""))], fmt).date()
            except ValueError:
                continue
        raise ValueError(f"Date OFX invalide : {raw!r}")

    def parse(self, stream: IO[bytes]) -> list[ParsedTransaction]:
        # OFX peut être en latin-1 (banques françaises historiques) ou UTF-8.
        raw = stream.read()
        for enc in ("utf-8-sig", "utf-8", "latin-1"):
            try:
                text = raw.decode(enc)
                break
            except UnicodeDecodeError:
                continue
        else:
            raise ValueError("Impossible de décoder le fichier OFX")

        out: list[ParsedTransaction] = []

        for block in _TX_BLOCK.findall(text):
            fields = {k.upper(): v.strip() for k, v in _FIELD.findall(block)}
            try:
                tx_date = self._parse_ofx_date(fields["DTPOSTED"])
                amount = Decimal(fields["TRNAMT"].replace(",", "."))
                label = fields.get("NAME") or fields.get("MEMO") or "(sans libellé)"
                fitid = fields.get("FITID")

                out.append(
                    ParsedTransaction(
                        transaction_date=tx_date,
                        booking_date=tx_date,
                        amount=amount,
                        currency="EUR",
                        raw_label=label,
                        label=label,
                        external_id=fitid,
                    )
                )
            except (KeyError, ValueError) as exc:
                logger.warning("Bloc OFX ignoré (%s)", exc)
                continue

        logger.info("OFX : %d transactions parsées", len(out))
        return out
