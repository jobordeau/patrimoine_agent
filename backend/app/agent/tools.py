"""Registry des outils exposés à l'agent IA.

Chaque outil est défini par :
- un nom (visible par le LLM)
- une description (le LLM lit ça pour décider quand appeler l'outil)
- un schéma JSON des paramètres (validation auto)
- une fonction d'exécution
- un flag `is_write` qui décide si une confirmation utilisateur est requise

Format des `definition` : compatible OpenAI / OpenRouter / Ollama
(via le standard du tool calling). Le même format est consommé par
Claude, GPT, Llama 3.1, Qwen 2.5, etc. — c'est volontaire pour le swap.

ATTENTION pour les tools d'écriture : ils ne sont JAMAIS appelés
directement depuis le LLM dans la V1. Le service agent les détecte,
crée une AgentAction en statut PROPOSED, et attend que l'utilisateur
confirme via l'UI avant exécution.
"""
from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Any

from sqlalchemy.orm import Session

from app.core.logging import get_logger
from app.services.account_service import AccountService
from app.services.categorization_service import CategorizationService
from app.services.net_worth_service import NetWorthService
from app.services.transaction_service import TransactionService

logger = get_logger(__name__)


@dataclass
class Tool:
    """Définition d'un outil exposé au LLM."""

    name: str
    description: str
    parameters: dict[str, Any]
    handler: Callable[[Session, str, dict], Any]  # (db, user_id, args) -> résultat
    is_write: bool = False  # si True, demande confirmation avant exécution

    def to_openai_format(self) -> dict[str, Any]:
        """Convertit en format `tool` standard OpenAI / Ollama / OpenRouter."""
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.parameters,
            },
        }


# === Helpers de sérialisation ===

def _serialize(obj: Any) -> Any:
    """Rend un objet JSON-sérialisable (Decimal, date, ORM, etc.)."""
    if isinstance(obj, Decimal):
        return float(obj)
    if isinstance(obj, date):
        return obj.isoformat()
    if hasattr(obj, "model_dump"):  # Pydantic
        return _serialize(obj.model_dump())
    if isinstance(obj, dict):
        return {k: _serialize(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_serialize(v) for v in obj]
    if hasattr(obj, "__dict__"):
        # ORM ou dataclass : on prend les champs publics
        return {
            k: _serialize(v)
            for k, v in obj.__dict__.items()
            if not k.startswith("_")
        }
    return obj


# === Handlers (lecture seule) ===

def _get_net_worth(db: Session, user_id: str, _args: dict) -> Any:
    snapshot = NetWorthService(db).current_snapshot(user_id)
    return _serialize(snapshot)


def _get_net_worth_history(db: Session, user_id: str, args: dict) -> Any:
    start = date.fromisoformat(args["start"]) if args.get("start") else None
    end = date.fromisoformat(args["end"]) if args.get("end") else None
    history = NetWorthService(db).history(user_id, start=start, end=end)
    # Limite à 60 points pour ne pas exploser le contexte LLM.
    points = history.points
    if len(points) > 60:
        # Sous-échantillonnage uniforme
        step = len(points) // 60
        points = points[::step]
    return _serialize({"currency": history.currency, "points": points})


def _list_accounts(db: Session, user_id: str, _args: dict) -> Any:
    accounts = AccountService(db).list_for_user(user_id, only_active=True)
    return _serialize(
        [
            {
                "id": a.id,
                "name": a.name,
                "kind": a.kind.value,
                "institution": a.institution,
                "currency": a.currency,
                "current_balance": a.current_balance,
            }
            for a in accounts
        ]
    )


def _list_transactions(db: Session, user_id: str, args: dict) -> Any:
    rows, total = TransactionService(db).list(
        user_id,
        account_id=args.get("account_id"),
        category_id=args.get("category_id"),
        start=date.fromisoformat(args["start"]) if args.get("start") else None,
        end=date.fromisoformat(args["end"]) if args.get("end") else None,
        search=args.get("search"),
        limit=min(int(args.get("limit", 50)), 200),
        offset=int(args.get("offset", 0)),
    )
    return _serialize(
        {
            "total": total,
            "items": [
                {
                    "id": t.id,
                    "date": t.transaction_date,
                    "amount": t.amount,
                    "label": t.label,
                    "category_id": t.category_id,
                    "account_id": t.account_id,
                }
                for t in rows
            ],
        }
    )


def _stats_by_category(db: Session, user_id: str, args: dict) -> Any:
    start = date.fromisoformat(args["start"]) if args.get("start") else None
    end = date.fromisoformat(args["end"]) if args.get("end") else None
    return _serialize(TransactionService(db).stats_by_category(user_id, start=start, end=end))


# === Handlers (écriture) ===

def _update_transaction(db: Session, user_id: str, args: dict) -> Any:
    from app.schemas.transaction import TransactionUpdate

    payload = TransactionUpdate(
        label=args.get("label"),
        category_id=args.get("category_id"),
        notes=args.get("notes"),
    )
    tx = TransactionService(db).update(user_id, args["transaction_id"], payload)
    if tx is None:
        return {"error": "Transaction introuvable"}
    return _serialize({"id": tx.id, "label": tx.label, "category_id": tx.category_id})


def _categorize_all(db: Session, user_id: str, args: dict) -> Any:
    only_unc = args.get("only_uncategorized", True)
    result = CategorizationService(db).categorize_user_transactions(
        user_id, only_uncategorized=only_unc
    )
    return _serialize({
        "examined": result.examined,
        "categorized": result.categorized,
        "already_categorized": result.already_categorized,
        "unmatched": result.unmatched,
    })


# === Définition du registry ===

TOOLS: list[Tool] = [
    # --- Lecture seule ---
    Tool(
        name="get_net_worth",
        description=(
            "Renvoie le patrimoine net actuel de l'utilisateur, ventilé par "
            "compte et par type d'asset (compte courant, livret, PEA, crypto, "
            "immobilier, prêts...). À utiliser dès que l'utilisateur pose une "
            "question sur sa situation patrimoniale globale."
        ),
        parameters={"type": "object", "properties": {}, "required": []},
        handler=_get_net_worth,
    ),
    Tool(
        name="get_net_worth_history",
        description=(
            "Renvoie l'historique de l'évolution du patrimoine net sur une "
            "période donnée (max 60 points sous-échantillonnés). Utiliser pour "
            "répondre aux questions de progression / tendance."
        ),
        parameters={
            "type": "object",
            "properties": {
                "start": {
                    "type": "string",
                    "description": "Date de début au format YYYY-MM-DD (optionnel, défaut = il y a 1 an).",
                },
                "end": {
                    "type": "string",
                    "description": "Date de fin au format YYYY-MM-DD (optionnel, défaut = aujourd'hui).",
                },
            },
        },
        handler=_get_net_worth_history,
    ),
    Tool(
        name="list_accounts",
        description="Liste tous les comptes actifs de l'utilisateur avec leur solde courant.",
        parameters={"type": "object", "properties": {}, "required": []},
        handler=_list_accounts,
    ),
    Tool(
        name="list_transactions",
        description=(
            "Liste les transactions avec filtres. Supporte filtres par compte, "
            "catégorie, période, recherche texte. Retourne par défaut les 50 "
            "dernières (max 200 par appel). Pour analyser des dépenses ou "
            "trouver des transactions précises."
        ),
        parameters={
            "type": "object",
            "properties": {
                "account_id": {"type": "string", "description": "ID du compte à filtrer."},
                "category_id": {"type": "string", "description": "ID de la catégorie."},
                "start": {"type": "string", "description": "Date début YYYY-MM-DD."},
                "end": {"type": "string", "description": "Date fin YYYY-MM-DD."},
                "search": {
                    "type": "string",
                    "description": "Recherche dans les libellés (case-insensitive).",
                },
                "limit": {"type": "integer", "description": "Max résultats (défaut 50, max 200)."},
                "offset": {"type": "integer", "description": "Pagination (défaut 0)."},
            },
        },
        handler=_list_transactions,
    ),
    Tool(
        name="get_spending_by_category",
        description=(
            "Renvoie les statistiques de dépenses et revenus agrégées par "
            "catégorie sur une période. Idéal pour répondre à 'combien je "
            "dépense en restos ce mois-ci' ou 'quelle est ma plus grosse "
            "catégorie de dépense'."
        ),
        parameters={
            "type": "object",
            "properties": {
                "start": {"type": "string", "description": "Date début YYYY-MM-DD."},
                "end": {"type": "string", "description": "Date fin YYYY-MM-DD."},
            },
        },
        handler=_stats_by_category,
    ),
    # --- Écriture (mode agent, demande confirmation) ---
    Tool(
        name="update_transaction",
        description=(
            "Modifie une transaction existante : changer son libellé propre, "
            "lui assigner une catégorie, ou ajouter une note. NE PAS utiliser "
            "pour catégoriser massivement — utiliser `categorize_all` à la place."
        ),
        parameters={
            "type": "object",
            "properties": {
                "transaction_id": {"type": "string", "description": "ID de la transaction."},
                "label": {"type": "string", "description": "Nouveau libellé propre."},
                "category_id": {
                    "type": "string",
                    "description": "ID de catégorie (récupérer la liste via list_categories d'abord).",
                },
                "notes": {"type": "string", "description": "Notes libres."},
            },
            "required": ["transaction_id"],
        },
        handler=_update_transaction,
        is_write=True,
    ),
    Tool(
        name="categorize_all",
        description=(
            "Lance le moteur de règles de catégorisation sur toutes les "
            "transactions de l'utilisateur. Par défaut ne touche qu'aux "
            "non-catégorisées."
        ),
        parameters={
            "type": "object",
            "properties": {
                "only_uncategorized": {
                    "type": "boolean",
                    "description": "Si false, recatégorise même les transactions déjà catégorisées.",
                },
            },
        },
        handler=_categorize_all,
        is_write=True,
    ),
]


def get_tool(name: str) -> Tool | None:
    return next((t for t in TOOLS if t.name == name), None)


def tools_for_llm() -> list[dict[str, Any]]:
    """Renvoie la liste de tools au format LLM (OpenAI/Ollama)."""
    return [t.to_openai_format() for t in TOOLS]


def execute_tool(name: str, db: Session, user_id: str, args_json: str) -> str:
    """Exécute un tool et renvoie son résultat sérialisé en JSON string.

    Le LLM nous envoie les args en JSON string (standard OpenAI). On parse,
    on appelle le handler, on re-sérialise le résultat. En cas d'erreur on
    renvoie un objet `{"error": "..."}` plutôt que de planter — comme ça
    le LLM peut potentiellement réagir et s'expliquer.
    """
    tool = get_tool(name)
    if tool is None:
        return json.dumps({"error": f"Outil inconnu : {name}"})

    try:
        args = json.loads(args_json) if args_json else {}
    except json.JSONDecodeError as exc:
        return json.dumps({"error": f"Arguments JSON invalides : {exc}"})

    try:
        result = tool.handler(db, user_id, args)
        return json.dumps(result, ensure_ascii=False, default=str)
    except Exception as exc:  # noqa: BLE001
        logger.exception("Erreur d'exécution du tool %s", name)
        return json.dumps({"error": f"Échec exécution : {exc}"})
