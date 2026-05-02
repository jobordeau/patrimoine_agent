"""Registry des importateurs disponibles.

Pour ajouter un nouvel importateur :
1. Créer une classe qui hérite de BaseImporter dans un nouveau fichier.
2. L'ajouter à `IMPORTERS` ci-dessous.
3. C'est tout.
"""
from app.importers.base import BaseImporter, ImportResult, ParsedTransaction
from app.importers.boursobank import BoursoBankCSVImporter
from app.importers.caisse_epargne import CaisseEpargneCSVImporter
from app.importers.ofx import OFXImporter
from app.importers.revolut import RevolutCSVImporter

IMPORTERS: dict[str, type[BaseImporter]] = {
    "boursobank_csv": BoursoBankCSVImporter,
    "caisse_epargne_csv": CaisseEpargneCSVImporter,
    "revolut_csv": RevolutCSVImporter,
    "ofx": OFXImporter,
}


def get_importer(name: str) -> BaseImporter:
    """Instancie un importateur par son nom."""
    if name not in IMPORTERS:
        raise ValueError(f"Importateur inconnu : {name}. Disponibles : {list(IMPORTERS)}")
    return IMPORTERS[name]()


__all__ = [
    "BaseImporter",
    "ImportResult",
    "ParsedTransaction",
    "get_importer",
    "IMPORTERS",
]
