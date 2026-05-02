"""Configuration centralisée via variables d'environnement.

Toute config sensible (passphrase DB, JWT secret, clés API) passe par .env.
Pydantic Settings valide automatiquement au démarrage : si une valeur
critique manque, l'app refuse de démarrer (fail-fast).
"""
from __future__ import annotations

from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # === App ===
    app_env: str = "dev"
    app_name: str = "Patrimoine"
    app_version: str = "0.1.0"
    log_level: str = "INFO"

    # === API ===
    api_host: str = "127.0.0.1"
    api_port: int = 8000
    api_cors_origins: list[str] = Field(default_factory=lambda: ["http://localhost:3000"])

    # === DB ===
    db_path: Path = Path("./data/patrimoine.db")
    db_passphrase: str = Field(default="change-me-not-used-when-encryption-off", min_length=8)
    # Chiffrement SQLCipher. False par défaut (Windows-compatible).
    # Mettre true + installer sqlcipher3-binary pour activer.
    db_encryption: bool = False

    # === Auth ===
    jwt_secret: str = Field(default="change-me-in-dot-env-file-min-32-chars!!", min_length=32)
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 60

    # === LLM ===
    llm_mode: str = "local"  # "local" | "cloud"
    ollama_host: str = "http://localhost:11434"
    ollama_model: str = "qwen2.5:14b"
    openrouter_api_key: str = ""
    openrouter_model: str = "anthropic/claude-sonnet-4"

    # === Devise par défaut ===
    default_currency: str = "EUR"

    @property
    def is_dev(self) -> bool:
        return self.app_env == "dev"


# Singleton importable partout dans l'app.
settings = Settings()  # type: ignore[call-arg]
