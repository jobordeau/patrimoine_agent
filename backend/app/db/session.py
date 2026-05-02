"""Connexion DB — SQLite vanilla par défaut, SQLCipher si activé.

SQLCipher chiffre le fichier .db at-rest (AES-256). C'est la cible long
terme, mais il nécessite une compilation native qui n'est pas disponible
en wheel précompilé sur Windows.

Comportement :
  DB_ENCRYPTION=false (défaut) → SQLite standard, aucune dépendance.
  DB_ENCRYPTION=true            → tente SQLCipher ; erreur claire si
                                  la lib n'est pas installée.

Init lazy : l'engine n'est créé qu'à la première utilisation, ce qui
permet aux tests d'injecter un engine alternatif avant l'init.
"""
from __future__ import annotations

from collections.abc import Generator
from typing import Optional

from sqlalchemy import create_engine, event, text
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
    settings.db_path.parent.mkdir(parents=True, exist_ok=True)

    use_encryption = getattr(settings, "db_encryption", False)

    if use_encryption:
        # SQLCipher — nécessite sqlcipher3-binary (Linux/Mac) ou une
        # compilation manuelle sur Windows.
        try:
            import pysqlcipher3  # noqa: F401
        except ImportError as exc:
            raise RuntimeError(
                "DB_ENCRYPTION=true mais pysqlcipher3 n'est pas installé.\n"
                "  Linux/Mac : pip install sqlcipher3-binary\n"
                "  Windows   : voir docs/ENCRYPTION.md\n"
                "  Ou désactiver le chiffrement : DB_ENCRYPTION=false"
            ) from exc

        url = f"sqlite+pysqlcipher://:{settings.db_passphrase}@/{settings.db_path}"
        logger.info("DB chiffrée (SQLCipher) : %s", settings.db_path)
    else:
        # SQLite standard — fonctionne partout sans dépendance externe.
        url = f"sqlite:///{settings.db_path}"
        logger.info(
            "DB SQLite (non chiffrée) : %s — "
            "mettre DB_ENCRYPTION=true pour activer le chiffrement",
            settings.db_path,
        )

    engine = create_engine(
        url,
        echo=False,
        future=True,
        connect_args={"check_same_thread": False},
    )

    @event.listens_for(engine, "connect")
    def _set_pragmas(dbapi_connection, _connection_record):  # type: ignore[no-untyped-def]
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.close()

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
    """Remplace l'engine pour les tests (SQLite in-memory)."""
    global _engine, _session_factory
    _engine = engine
    _session_factory = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)


def get_db() -> Generator[Session, None, None]:
    """Dépendance FastAPI."""
    db = get_session_factory()()
    try:
        yield db
    finally:
        db.close()


def SessionLocal() -> Session:  # noqa: N802
    return get_session_factory()()
