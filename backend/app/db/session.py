"""Connexion DB chiffrée via SQLCipher.

SQLCipher ajoute du chiffrement transparent à SQLite : le fichier .db
sur disque est entièrement chiffré (AES-256). Sans la passphrase,
impossible de lire quoi que ce soit même avec un accès au fichier.

Init *lazy* : l'engine n'est créé qu'à la première utilisation. Ça
permet aux tests d'injecter un engine alternatif (SQLite vanilla en
mémoire) avant que le module n'ouvre la vraie DB.
"""
from __future__ import annotations

from collections.abc import Generator
from typing import Optional

from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)


class Base(DeclarativeBase):
    """Base déclarative pour tous les modèles SQLAlchemy."""

    pass


_engine: Optional[Engine] = None
_session_factory: Optional[sessionmaker] = None


def _build_engine() -> Engine:
    """Crée l'engine SQLAlchemy en s'assurant que SQLCipher est utilisé."""
    settings.db_path.parent.mkdir(parents=True, exist_ok=True)
    url = f"sqlite+pysqlcipher://:{settings.db_passphrase}@/{settings.db_path}"
    engine = create_engine(
        url,
        echo=False,
        future=True,
        connect_args={"check_same_thread": False},
    )

    @event.listens_for(engine, "connect")
    def _set_sqlite_pragma(dbapi_connection, _connection_record):  # type: ignore[no-untyped-def]
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.close()

    logger.info("DB engine initialisé : %s", settings.db_path)
    return engine


def get_engine() -> Engine:
    global _engine
    if _engine is None:
        _engine = _build_engine()
    return _engine


def get_session_factory() -> sessionmaker:
    global _session_factory
    if _session_factory is None:
        _session_factory = sessionmaker(
            bind=get_engine(), autoflush=False, autocommit=False, future=True
        )
    return _session_factory


def set_engine_for_testing(engine: Engine) -> None:
    """Hook pour les tests : remplace l'engine par un alternatif (in-memory)."""
    global _engine, _session_factory
    _engine = engine
    _session_factory = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)


def get_db() -> Generator[Session, None, None]:
    """Dépendance FastAPI : ouvre une session, la ferme proprement après usage."""
    db = get_session_factory()()
    try:
        yield db
    finally:
        db.close()


def SessionLocal() -> Session:  # noqa: N802
    """Compat avec ``from app.db.session import SessionLocal``."""
    return get_session_factory()()
