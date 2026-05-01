"""Routes API : /api/v1/import.

Upload de fichier CSV/OFX, association à un compte, retour de stats
d'import (parsé / inséré / skip / erreurs).
"""
from __future__ import annotations

from fastapi import APIRouter, File, Form, HTTPException, UploadFile

from app.api.deps import CurrentUser, DbSession
from app.importers import IMPORTERS, get_importer
from app.services.account_service import AccountService
from app.services.import_service import ImportService

router = APIRouter(prefix="/import", tags=["import"])


@router.get("/sources")
def list_sources() -> dict:
    """Liste les importateurs disponibles."""
    return {"sources": list(IMPORTERS.keys())}


@router.post("/transactions")
def import_transactions(
    db: DbSession,
    user: CurrentUser,
    account_id: str = Form(...),
    source: str = Form(...),
    file: UploadFile = File(...),
) -> dict:
    """Importe un fichier CSV/OFX dans un compte donné.

    - `account_id` : compte cible.
    - `source` : nom de l'importateur (`boursobank_csv`, `ofx`, …).
    - `file` : le fichier uploadé.
    """
    if AccountService(db).get(user.id, account_id) is None:
        raise HTTPException(status_code=404, detail="Compte introuvable")

    try:
        importer = get_importer(source)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    try:
        parsed = importer.parse(file.file)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=f"Fichier invalide : {exc}") from exc

    result = ImportService(db).import_transactions(user.id, account_id, parsed)
    return {
        "parsed": result.parsed,
        "inserted": result.inserted,
        "skipped": result.skipped,
        "errors": result.errors,
    }
