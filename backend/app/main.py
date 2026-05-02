"""Point d'entrée de l'application FastAPI.

Démarrage :
    uvicorn app.main:app --reload

Swagger UI auto sur /docs, ReDoc sur /redoc.
"""
from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1 import api_router
from app.core.config import settings
from app.core.logging import get_logger, setup_logging

setup_logging()
logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Hook startup/shutdown.

    Pour l'instant on log juste le démarrage. Plus tard on y mettra :
    - démarrage du scheduler APScheduler (jobs de sync)
    - connexion à Ollama / vérification du LLM
    - démarrage du serveur MCP
    """
    logger.info("Démarrage de %s v%s (env=%s)", settings.app_name, settings.app_version, settings.app_env)
    logger.info("Base de données : %s", settings.db_path)
    yield
    logger.info("Arrêt de l'application")


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="Gestion et croissance du patrimoine, local-first, avec agent IA.",
    lifespan=lifespan,
    docs_url="/docs" if settings.is_dev else None,
    redoc_url="/redoc" if settings.is_dev else None,
)

# CORS pour le front Next.js en dev.
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.api_cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router)


@app.get("/health", tags=["meta"])
def health() -> dict:
    """Endpoint de santé : utile pour Docker, monitoring, smoke tests."""
    return {"status": "ok", "app": settings.app_name, "version": settings.app_version}
