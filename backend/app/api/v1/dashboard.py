"""Routes API : /api/v1/dashboard.

Endpoints qui agrègent les données pour les écrans de dashboard.
"""
from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Query

from app.api.deps import CurrentUser, DbSession
from app.schemas.dashboard import NetWorthHistory, NetWorthSnapshot
from app.services.net_worth_service import NetWorthService

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("/net-worth", response_model=NetWorthSnapshot)
def net_worth_now(db: DbSession, user: CurrentUser) -> NetWorthSnapshot:
    """Patrimoine actuel ventilé par compte et par type."""
    return NetWorthService(db).current_snapshot(user.id)


@router.get("/net-worth/history", response_model=NetWorthHistory)
def net_worth_history(
    db: DbSession,
    user: CurrentUser,
    start: date | None = Query(default=None),
    end: date | None = Query(default=None),
) -> NetWorthHistory:
    """Évolution historique du patrimoine sur une fenêtre.

    - Sans paramètres : 12 derniers mois.
    - `start` et `end` au format YYYY-MM-DD.
    """
    return NetWorthService(db).history(user.id, start=start, end=end)
