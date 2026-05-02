"""Routes API : /api/v1/agent.

- POST /chat : envoie un message, reçoit la réponse (avec éventuellement
  une action en attente de confirmation).
- POST /actions/{id}/confirm : confirme et exécute une action proposée.
- POST /actions/{id}/reject : rejette une action proposée.
- GET  /actions : historique des actions de l'agent.
- GET  /status : ping du LLM (sait-il qu'on est là ? le modèle est-il dispo ?).
"""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import select

from app.agent.llm import get_llm_client
from app.agent.service import AgentService
from app.api.deps import CurrentUser, DbSession
from app.core.config import settings
from app.core.logging import get_logger
from app.models.agent import AgentAction

logger = get_logger(__name__)

router = APIRouter(prefix="/agent", tags=["agent"])


class ChatRequest(BaseModel):
    """Requête chat.

    `messages` est l'historique complet côté frontend (sauf le system prompt
    qui est injecté côté backend). Format OpenAI standard : list de dicts
    avec `role` et `content` au minimum.
    """

    messages: list[dict[str, Any]]


class PendingActionDTO(BaseModel):
    action_id: str
    tool_name: str
    arguments: dict[str, Any]
    description: str


class ChatResponse(BaseModel):
    content: str
    new_messages: list[dict[str, Any]]
    pending_action: PendingActionDTO | None
    model: str
    iterations: int


@router.get("/status")
async def status() -> dict:
    """Ping du LLM configuré : indique le mode et la dispo."""
    info: dict[str, Any] = {
        "mode": settings.llm_mode,
        "model": (
            settings.ollama_model if settings.llm_mode == "local" else settings.openrouter_model
        ),
    }

    # Test de connectivité minimal.
    try:
        client = get_llm_client()
        info["model_name"] = client.model_name
        info["available"] = True
    except Exception as exc:  # noqa: BLE001
        info["available"] = False
        info["error"] = str(exc)

    return info


@router.post("/chat", response_model=ChatResponse)
async def chat(
    payload: ChatRequest,
    db: DbSession,
    user: CurrentUser,
) -> ChatResponse:
    """Lance un tour de conversation avec l'agent."""
    try:
        llm = get_llm_client()
    except ValueError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    service = AgentService(db, llm)
    try:
        turn = await service.run_turn(user.id, payload.messages)
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    return ChatResponse(
        content=turn.content,
        new_messages=turn.new_messages,
        pending_action=(
            PendingActionDTO(
                action_id=turn.pending_action.action_id,
                tool_name=turn.pending_action.tool_name,
                arguments=turn.pending_action.arguments,
                description=turn.pending_action.description,
            )
            if turn.pending_action
            else None
        ),
        model=turn.model,
        iterations=turn.iterations,
    )


@router.post("/actions/{action_id}/confirm")
async def confirm_action(
    action_id: str,
    db: DbSession,
    user: CurrentUser,
) -> dict:
    """Exécute une action précédemment proposée par l'agent."""
    llm = get_llm_client()
    service = AgentService(db, llm)
    result = service.confirm_action(user.id, action_id)
    if "error" in result:
        raise HTTPException(status_code=400, detail=result["error"])
    return result


@router.post("/actions/{action_id}/reject")
async def reject_action(
    action_id: str,
    db: DbSession,
    user: CurrentUser,
) -> dict:
    """Rejette une action proposée par l'agent."""
    llm = get_llm_client()
    service = AgentService(db, llm)
    result = service.reject_action(user.id, action_id)
    if "error" in result:
        raise HTTPException(status_code=400, detail=result["error"])
    return result


@router.get("/actions")
def list_actions(
    db: DbSession,
    user: CurrentUser,
    limit: int = Query(default=50, ge=1, le=200),
) -> list[dict]:
    """Historique des actions effectuées (ou proposées) par l'agent."""
    rows = db.scalars(
        select(AgentAction)
        .where(AgentAction.user_id == user.id)
        .order_by(AgentAction.created_at.desc())
        .limit(limit)
    ).all()
    return [
        {
            "id": a.id,
            "tool_name": a.tool_name,
            "arguments": a.arguments_json,
            "status": a.status.value,
            "result": a.result,
            "llm_model": a.llm_model,
            "created_at": a.created_at.isoformat(),
        }
        for a in rows
    ]
