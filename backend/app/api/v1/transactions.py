"""Routes API : /api/v1/transactions."""
from __future__ import annotations

from datetime import date
from decimal import Decimal

from fastapi import APIRouter, HTTPException, Query, status
from pydantic import BaseModel

from app.api.deps import CurrentUser, DbSession
from app.schemas.transaction import TransactionRead, TransactionUpdate
from app.services.categorization_service import CategorizationService
from app.services.transaction_service import TransactionService

router = APIRouter(prefix="/transactions", tags=["transactions"])


class TransactionListResponse(BaseModel):
    """Pagination wrapper."""

    total: int
    limit: int
    offset: int
    items: list[TransactionRead]


@router.get("", response_model=TransactionListResponse)
def list_transactions(
    db: DbSession,
    user: CurrentUser,
    account_id: str | None = None,
    category_id: str | None = None,
    start: date | None = None,
    end: date | None = None,
    search: str | None = None,
    min_amount: Decimal | None = None,
    max_amount: Decimal | None = None,
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
) -> TransactionListResponse:
    """Liste les transactions avec filtres et pagination.

    Tous les filtres sont combinables. Le `search` matche sur le libellé
    propre, le libellé brut, et les notes (case-insensitive).
    """
    service = TransactionService(db)
    rows, total = service.list(
        user.id,
        account_id=account_id,
        category_id=category_id,
        start=start,
        end=end,
        search=search,
        min_amount=min_amount,
        max_amount=max_amount,
        limit=limit,
        offset=offset,
    )
    return TransactionListResponse(
        total=total,
        limit=limit,
        offset=offset,
        items=[TransactionRead.model_validate(r) for r in rows],
    )


@router.get("/stats/by-category")
def stats_by_category(
    db: DbSession,
    user: CurrentUser,
    start: date | None = None,
    end: date | None = None,
) -> list[dict]:
    """Agrégation dépenses/revenus par catégorie sur une période."""
    return TransactionService(db).stats_by_category(user.id, start=start, end=end)


@router.get("/{tx_id}", response_model=TransactionRead)
def get_transaction(tx_id: str, db: DbSession, user: CurrentUser) -> TransactionRead:
    tx = TransactionService(db).get(user.id, tx_id)
    if tx is None:
        raise HTTPException(status_code=404, detail="Transaction introuvable")
    return TransactionRead.model_validate(tx)


@router.patch("/{tx_id}", response_model=TransactionRead)
def update_transaction(
    tx_id: str,
    payload: TransactionUpdate,
    db: DbSession,
    user: CurrentUser,
) -> TransactionRead:
    tx = TransactionService(db).update(user.id, tx_id, payload)
    if tx is None:
        raise HTTPException(status_code=404, detail="Transaction introuvable")
    return TransactionRead.model_validate(tx)


@router.delete("/{tx_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_transaction(tx_id: str, db: DbSession, user: CurrentUser) -> None:
    if not TransactionService(db).delete(user.id, tx_id):
        raise HTTPException(status_code=404, detail="Transaction introuvable")


@router.post("/recategorize")
def recategorize_all(
    db: DbSession,
    user: CurrentUser,
    only_uncategorized: bool = True,
) -> dict:
    """Re-applique le moteur de règles à toutes les transactions.

    Par défaut ne touche que les non-catégorisées. Mettre
    `only_uncategorized=false` pour tout recatégoriser (utile après
    avoir modifié les règles).
    """
    result = CategorizationService(db).categorize_user_transactions(
        user.id, only_uncategorized=only_uncategorized
    )
    return {
        "examined": result.examined,
        "categorized": result.categorized,
        "already_categorized": result.already_categorized,
        "unmatched": result.unmatched,
    }
