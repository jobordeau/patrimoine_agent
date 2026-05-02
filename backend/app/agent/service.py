"""Service agent IA — orchestrateur de la conversation.

Boucle principale :
1. Reçoit les messages de la conversation (historique + nouveau message user)
2. Appelle le LLM avec les outils disponibles
3. Si le LLM appelle un tool de lecture → exécute, ré-appelle le LLM
4. Si le LLM appelle un tool d'écriture → on ne l'exécute PAS,
   on renvoie au frontend une `pending_action` qui sera confirmée par l'user
5. Si pas de tool calls → on renvoie la réponse finale

Limite : max 10 itérations pour éviter qu'un LLM bavard nous fasse une
boucle infinie sur des appels de tools.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any

from sqlalchemy.orm import Session

from app.agent.llm import LLMClient, ToolCall
from app.agent.tools import execute_tool, get_tool, tools_for_llm
from app.core.logging import get_logger
from app.models.agent import ActionStatus, AgentAction

logger = get_logger(__name__)

MAX_ITERATIONS = 10


SYSTEM_PROMPT = """Tu es un assistant patrimonial personnel intégré à une application de gestion de patrimoine en français.

Ton utilisateur a son patrimoine (comptes bancaires, livrets, transactions, catégories) accessibles via les outils. Tu dois TOUJOURS appeler les outils pertinents pour répondre — ne fabrique JAMAIS de chiffres ou de données.

Style de réponse :
- Tutoie l'utilisateur, ton chaleureux et professionnel.
- Réponds en français, format markdown léger autorisé (gras, listes, tableaux compacts).
- Affiche les montants en euros avec le format français (1 234,56 €).
- Sois concis. Pas de blabla ni de répétition de la question. Va à l'essentiel.
- Cite les chiffres précis quand pertinent, mais résume — ne déballe pas une liste de 100 transactions.

Pour les actions qui modifient les données (catégorisation, modification de transaction) :
- Annonce ce que tu vas faire avant d'appeler le tool.
- L'utilisateur recevra une demande de confirmation à laquelle il devra répondre.

Tu ne donnes pas de conseil financier réglementé (CGP). Tu donnes des observations, des analyses de tendances, des rappels (frais récurrents, dépenses anormales, ratios). Si on te demande "dois-je investir", tu rappelles que tu n'es pas conseiller agréé et tu présentes les facteurs à considérer.
"""


@dataclass
class PendingAction:
    """Action proposée par l'agent, en attente de confirmation utilisateur."""

    action_id: str       # ID de l'AgentAction en DB
    tool_name: str
    arguments: dict[str, Any]
    description: str     # description humaine pour l'UI


@dataclass
class AgentTurn:
    """Résultat d'un tour de conversation."""

    # Réponse texte finale du LLM (peut être vide si juste pending_action).
    content: str = ""

    # Messages générés à ajouter à l'historique de conversation
    # (assistant + tool messages). Le frontend les renvoie au prochain turn.
    new_messages: list[dict[str, Any]] = field(default_factory=list)

    # Si une action d'écriture est proposée, on la met ici. Le frontend
    # affiche une modale de confirmation. Quand l'user confirme, il appelle
    # un endpoint séparé pour exécuter.
    pending_action: PendingAction | None = None

    # Modèle utilisé.
    model: str = ""

    # Nombre d'itérations LLM (pour debug).
    iterations: int = 0


class AgentService:
    def __init__(self, db: Session, llm: LLMClient) -> None:
        self.db = db
        self.llm = llm

    async def run_turn(
        self,
        user_id: str,
        messages: list[dict[str, Any]],
    ) -> AgentTurn:
        """Lance un tour de conversation.

        `messages` doit contenir tout l'historique côté frontend (system
        prompt automatiquement injecté si absent + messages user/assistant/tool).
        """
        # Injecte le system prompt en tête s'il n'y est pas déjà.
        if not messages or messages[0].get("role") != "system":
            messages = [{"role": "system", "content": SYSTEM_PROMPT}] + list(messages)
        else:
            messages = list(messages)

        turn = AgentTurn(model=self.llm.model_name)
        tools = tools_for_llm()

        for iteration in range(MAX_ITERATIONS):
            turn.iterations = iteration + 1
            response = await self.llm.chat(messages=messages, tools=tools)
            logger.info(
                "Agent iter %d : finish=%s tool_calls=%d",
                iteration + 1,
                response.finish_reason,
                len(response.tool_calls),
            )

            if not response.has_tool_calls:
                # Réponse finale sans tool calls : on rend la main.
                turn.content = response.content
                turn.new_messages.append({
                    "role": "assistant",
                    "content": response.content,
                })
                return turn

            # Le LLM a demandé un ou plusieurs tools.
            # On vérifie d'abord s'il y en a un d'écriture → on suspend pour
            # demander confirmation.
            for tc in response.tool_calls:
                tool = get_tool(tc.name)
                if tool is None:
                    continue
                if tool.is_write:
                    pending = self._propose_action(user_id, tc)
                    turn.content = response.content or self._describe_action(tc)
                    turn.pending_action = pending
                    # On ajoute le message assistant tel quel — l'historique
                    # sera complété quand l'action sera confirmée.
                    turn.new_messages.append({
                        "role": "assistant",
                        "content": response.content or "",
                        "tool_calls": [
                            {
                                "id": tc.id,
                                "type": "function",
                                "function": {"name": tc.name, "arguments": tc.arguments_json},
                            }
                            for tc in response.tool_calls
                        ],
                    })
                    return turn

            # Tous les tools sont en lecture seule → exécution immédiate.
            assistant_msg: dict[str, Any] = {
                "role": "assistant",
                "content": response.content or "",
                "tool_calls": [
                    {
                        "id": tc.id,
                        "type": "function",
                        "function": {"name": tc.name, "arguments": tc.arguments_json},
                    }
                    for tc in response.tool_calls
                ],
            }
            messages.append(assistant_msg)
            turn.new_messages.append(assistant_msg)

            for tc in response.tool_calls:
                result_json = execute_tool(tc.name, self.db, user_id, tc.arguments_json)
                tool_msg = {
                    "role": "tool",
                    "tool_call_id": tc.id,
                    "content": result_json,
                }
                messages.append(tool_msg)
                turn.new_messages.append(tool_msg)

            # On continue la boucle pour que le LLM puisse synthétiser à
            # partir des résultats de tools.

        # Si on sort de la boucle sans réponse finale, on coupe.
        turn.content = (
            "(L'agent a atteint la limite d'itérations sans conclure. "
            "Reformule ta question ou demande-lui de résumer.)"
        )
        return turn

    def _propose_action(self, user_id: str, tc: ToolCall) -> PendingAction:
        """Crée une AgentAction en statut PROPOSED et renvoie un PendingAction."""
        action = AgentAction(
            user_id=user_id,
            tool_name=tc.name,
            arguments_json=tc.arguments_json,
            status=ActionStatus.PROPOSED,
            llm_model=self.llm.model_name,
        )
        self.db.add(action)
        self.db.commit()
        self.db.refresh(action)

        try:
            args = json.loads(tc.arguments_json or "{}")
        except json.JSONDecodeError:
            args = {}

        return PendingAction(
            action_id=action.id,
            tool_name=tc.name,
            arguments=args,
            description=self._describe_action(tc),
        )

    @staticmethod
    def _describe_action(tc: ToolCall) -> str:
        """Description humaine d'une action proposée pour l'UI."""
        descriptions = {
            "update_transaction": "Modifier une transaction",
            "categorize_all": "Lancer la catégorisation automatique sur toutes les transactions",
        }
        return descriptions.get(tc.name, f"Exécuter {tc.name}")

    def confirm_action(self, user_id: str, action_id: str) -> dict[str, Any]:
        """Exécute une action précédemment proposée et marque son statut."""
        action = self.db.get(AgentAction, action_id)
        if action is None or action.user_id != user_id:
            return {"error": "Action introuvable"}
        if action.status != ActionStatus.PROPOSED:
            return {"error": f"Action déjà traitée (statut : {action.status.value})"}

        result_json = execute_tool(
            action.tool_name, self.db, user_id, action.arguments_json
        )
        try:
            result = json.loads(result_json)
        except json.JSONDecodeError:
            result = {"raw": result_json}

        if isinstance(result, dict) and "error" in result:
            action.status = ActionStatus.FAILED
            action.result = result_json
        else:
            action.status = ActionStatus.CONFIRMED
            action.result = result_json
        self.db.commit()

        return {"status": action.status.value, "result": result}

    def reject_action(self, user_id: str, action_id: str) -> dict[str, Any]:
        """Rejette une action proposée."""
        action = self.db.get(AgentAction, action_id)
        if action is None or action.user_id != user_id:
            return {"error": "Action introuvable"}
        if action.status != ActionStatus.PROPOSED:
            return {"error": f"Action déjà traitée (statut : {action.status.value})"}
        action.status = ActionStatus.REJECTED
        self.db.commit()
        return {"status": "rejected"}
