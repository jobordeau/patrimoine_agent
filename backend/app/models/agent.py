"""Modèle d'audit log pour les actions de l'agent IA.

Chaque fois que l'agent exécute une action qui modifie l'état de
l'application (créer un compte, modifier une transaction, etc.), on
enregistre une AgentAction. C'est crucial pour :
- l'auditabilité (qu'est-ce que l'agent a fait dans mon dos ?)
- la possibilité d'undo (à venir)
- le debug si un comportement bizarre apparaît

Les conversations elles-mêmes ne sont pas persistées dans cette V1 :
le frontend gère l'historique en mémoire. C'est volontaire pour limiter
la surface du MVP. On ajoutera la persistence plus tard.
"""
from __future__ import annotations

import enum

from sqlalchemy import Enum, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.mixins import IdMixin, TimestampMixin
from app.db.session import Base


class ActionStatus(str, enum.Enum):
    """États possibles d'une action proposée par l'agent."""

    PROPOSED = "proposed"      # l'agent a proposé, en attente de confirmation
    CONFIRMED = "confirmed"    # confirmée et exécutée avec succès
    REJECTED = "rejected"      # rejetée par l'utilisateur
    FAILED = "failed"          # exécution échouée


class AgentAction(IdMixin, TimestampMixin, Base):
    __tablename__ = "agent_actions"

    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )

    # Nom du tool appelé : "create_account", "update_transaction", etc.
    tool_name: Mapped[str] = mapped_column(String(100), nullable=False, index=True)

    # Arguments fournis par le LLM (JSON sérialisé en string).
    # On stocke en Text pour pouvoir y mettre potentiellement de gros payloads.
    arguments_json: Mapped[str] = mapped_column(Text, nullable=False)

    status: Mapped[ActionStatus] = mapped_column(
        Enum(ActionStatus), nullable=False, default=ActionStatus.PROPOSED, index=True
    )

    # Résultat ou message d'erreur après exécution (JSON ou texte libre).
    result: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Modèle LLM utilisé au moment de la proposition (pour debug).
    llm_model: Mapped[str | None] = mapped_column(String(100), nullable=True)
