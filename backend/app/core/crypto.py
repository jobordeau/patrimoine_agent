"""Chiffrement applicatif des champs sensibles.

Quand SQLCipher n'est pas disponible (Windows en dev), on chiffre
quand même les valeurs ultra-sensibles (tokens DSP2, clés API LLM
cloud) avant de les écrire en base. Ça garantit qu'un dump de la DB
ne donne pas accès à ces secrets.

Algo : Fernet (AES-128-CBC + HMAC-SHA256), simple et battle-tested.
La clé est dérivée de la passphrase de l'app via PBKDF2.
"""
from __future__ import annotations

import base64
from functools import lru_cache

from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

from app.core.config import settings


@lru_cache(maxsize=1)
def _get_fernet() -> Fernet:
    """Dérive une clé Fernet depuis la passphrase de l'app.

    Le salt est dérivé du nom de l'app — pas un vrai salt aléatoire
    par installation, mais ça suffit pour chiffrer des champs en local
    (l'attaquant aurait déjà accès au code et à la config s'il pouvait
    voir la DB).
    """
    kdf = PBKDF2HMAC(
        algorithm=hashes.SHA256(),
        length=32,
        salt=settings.app_name.encode("utf-8").ljust(16, b"\x00")[:16],
        iterations=200_000,
    )
    key = base64.urlsafe_b64encode(kdf.derive(settings.db_passphrase.encode("utf-8")))
    return Fernet(key)


def encrypt(plaintext: str) -> str:
    """Chiffre une chaîne, renvoie un token base64 stockable en DB."""
    return _get_fernet().encrypt(plaintext.encode("utf-8")).decode("ascii")


def decrypt(token: str) -> str:
    """Déchiffre un token. Lève cryptography.fernet.InvalidToken si altéré."""
    return _get_fernet().decrypt(token.encode("ascii")).decode("utf-8")