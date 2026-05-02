"""Aggrégateur des routes v1.

Tous les nouveaux routeurs (alertes, etc.) viennent s'inclure ici.
"""
from fastapi import APIRouter

from app.api.v1 import (
    accounts,
    agent_routes,
    categories,
    dashboard,
    import_routes,
    transactions,
)

api_router = APIRouter(prefix="/api/v1")

api_router.include_router(accounts.router)
api_router.include_router(agent_routes.router)
api_router.include_router(categories.router)
api_router.include_router(dashboard.router)
api_router.include_router(import_routes.router)
api_router.include_router(transactions.router)
