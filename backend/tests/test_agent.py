"""Test agent end-to-end avec un LLM mocké.

On simule un LLM scripté pour vérifier que :
1. L'agent appelle les tools de lecture et synthétise.
2. L'agent suspend l'exécution sur un tool d'écriture (pending_action).
3. La confirmation/rejet d'action fonctionne.
4. L'audit log est correctement écrit.
"""
from __future__ import annotations

import asyncio
import json
import os
from typing import Any

os.environ.setdefault("DB_PASSPHRASE", "test-passphrase-not-really-used-here-but-required")
os.environ.setdefault("JWT_SECRET", "test-jwt-secret-not-really-used-here-but-required-32")
os.environ.setdefault("DB_PATH", "./data/test.db")

from decimal import Decimal  # noqa: E402

from sqlalchemy import create_engine, event  # noqa: E402

from app.db.session import Base, set_engine_for_testing, SessionLocal  # noqa: E402

test_engine = create_engine(
    "sqlite:///:memory:", future=True, connect_args={"check_same_thread": False}
)


@event.listens_for(test_engine, "connect")
def _fk_on(conn, _record):
    cur = conn.cursor()
    cur.execute("PRAGMA foreign_keys=ON")
    cur.close()


set_engine_for_testing(test_engine)

from app import models  # noqa: F401, E402
from app.agent.llm import ChatResponse, LLMClient, ToolCall  # noqa: E402
from app.agent.service import AgentService  # noqa: E402
from app.importers import get_importer  # noqa: E402
from app.models.account import AccountKind  # noqa: E402
from app.models.agent import ActionStatus, AgentAction  # noqa: E402
from app.models.user import User  # noqa: E402
from app.schemas.account import AccountCreate  # noqa: E402
from app.services.account_service import AccountService  # noqa: E402
from app.services.import_service import ImportService  # noqa: E402
from argon2 import PasswordHasher  # noqa: E402


class ScriptedLLM(LLMClient):
    """LLM mocké : renvoie une séquence pré-programmée de réponses.

    Chaque appel à `chat()` consomme la prochaine réponse de la liste.
    Pratique pour scénariser un test multi-tours sans dépendre d'Ollama.
    """

    def __init__(self, responses: list[ChatResponse]):
        self._responses = list(responses)
        self.calls: list[tuple[list[dict], list[dict] | None]] = []

    @property
    def model_name(self) -> str:
        return "scripted/test"

    async def chat(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
        temperature: float = 0.3,
    ) -> ChatResponse:
        self.calls.append((messages, tools))
        if not self._responses:
            raise RuntimeError("ScriptedLLM : plus de réponses disponibles")
        return self._responses.pop(0)


async def main() -> None:
    Base.metadata.create_all(test_engine)
    here = os.path.dirname(__file__)

    with SessionLocal() as db:
        # Setup : user, comptes, transactions importées
        user = User(
            email="me@local",
            password_hash=PasswordHasher().hash("x"),
            display_name="Test",
        )
        db.add(user)
        db.commit()
        db.refresh(user)

        bourso = AccountService(db).create(
            user.id,
            AccountCreate(
                name="BoursoBank",
                kind=AccountKind.CHECKING,
                institution="BoursoBank",
                initial_balance=Decimal("0"),
            ),
        )
        livret = AccountService(db).create(
            user.id,
            AccountCreate(
                name="Livret A",
                kind=AccountKind.SAVINGS,
                initial_balance=Decimal("8500"),
            ),
        )
        with open(os.path.join(here, "sample_boursobank.csv"), "rb") as f:
            parsed = get_importer("boursobank_csv").parse(f)
        ImportService(db).import_transactions(user.id, bourso.id, parsed)

        # === Scénario 1 : question pure lecture ===
        # Le LLM appelle d'abord get_net_worth, puis répond avec une synthèse.
        scripted_llm = ScriptedLLM([
            # Tour 1 : appelle un tool
            ChatResponse(
                content="",
                tool_calls=[
                    ToolCall(id="call_1", name="get_net_worth", arguments_json="{}"),
                ],
            ),
            # Tour 2 : synthèse finale
            ChatResponse(
                content="Ton patrimoine net est de **10 728,81 €**.",
            ),
        ])
        service = AgentService(db, scripted_llm)
        turn = await service.run_turn(
            user.id,
            messages=[{"role": "user", "content": "C'est quoi mon patrimoine ?"}],
        )

        assert turn.iterations == 2, f"iter KO : {turn.iterations}"
        assert "10 728,81" in turn.content, f"contenu KO : {turn.content!r}"
        # 1 message assistant avec tool_calls + 1 message tool + 1 message assistant final
        assert len(turn.new_messages) == 3, f"new_messages KO : {len(turn.new_messages)}"
        assert turn.new_messages[0]["role"] == "assistant"
        assert "tool_calls" in turn.new_messages[0]
        assert turn.new_messages[1]["role"] == "tool"
        assert turn.new_messages[2]["role"] == "assistant"
        assert turn.pending_action is None
        print("✓ Scénario 1 (lecture seule) : OK")
        print(f"   Iterations : {turn.iterations}")
        print(f"   Réponse : {turn.content}")

        # Vérifie que le tool a bien reçu les bonnes données
        tool_msg_content = json.loads(turn.new_messages[1]["content"])
        assert "net_worth" in tool_msg_content, f"tool result KO : {tool_msg_content}"
        print(f"   Tool a renvoyé net_worth = {tool_msg_content['net_worth']}")

        # === Scénario 2 : action d'écriture → suspendue pour confirmation ===
        scripted_llm2 = ScriptedLLM([
            ChatResponse(
                content="Je vais lancer la catégorisation auto.",
                tool_calls=[
                    ToolCall(
                        id="call_2",
                        name="categorize_all",
                        arguments_json='{"only_uncategorized": true}',
                    ),
                ],
            ),
        ])
        service2 = AgentService(db, scripted_llm2)
        turn2 = await service2.run_turn(
            user.id,
            messages=[{"role": "user", "content": "Catégorise tout."}],
        )

        assert turn2.pending_action is not None, "pending_action manquante"
        assert turn2.pending_action.tool_name == "categorize_all"
        assert turn2.pending_action.arguments == {"only_uncategorized": True}
        print("✓ Scénario 2 (action suspendue) : OK")
        print(f"   Action proposée : {turn2.pending_action.description}")
        print(f"   ID action : {turn2.pending_action.action_id[:8]}…")

        # Vérifie que l'AgentAction est en statut PROPOSED
        action_id = turn2.pending_action.action_id
        action = db.get(AgentAction, action_id)
        assert action is not None
        assert action.status == ActionStatus.PROPOSED
        print(f"   Statut DB : {action.status.value}")

        # === Scénario 3 : confirmation de l'action ===
        result = service2.confirm_action(user.id, action_id)
        assert result.get("status") == "confirmed", f"confirm KO : {result}"
        # Le tool categorize_all renvoie examined / categorized / etc.
        assert "categorized" in result["result"], f"result KO : {result}"
        print("✓ Scénario 3 (confirmation) : OK")
        print(f"   {result['result']['categorized']} transactions catégorisées suite à confirmation")

        db.refresh(action)
        assert action.status == ActionStatus.CONFIRMED
        print(f"   Statut DB après exécution : {action.status.value}")

        # === Scénario 4 : rejet d'une nouvelle action ===
        scripted_llm3 = ScriptedLLM([
            ChatResponse(
                content="Je vais re-catégoriser tout.",
                tool_calls=[
                    ToolCall(
                        id="call_3",
                        name="categorize_all",
                        arguments_json='{"only_uncategorized": false}',
                    ),
                ],
            ),
        ])
        service3 = AgentService(db, scripted_llm3)
        turn3 = await service3.run_turn(
            user.id, messages=[{"role": "user", "content": "Recatégorise tout."}]
        )
        reject_result = service3.reject_action(user.id, turn3.pending_action.action_id)
        assert reject_result.get("status") == "rejected"
        rejected = db.get(AgentAction, turn3.pending_action.action_id)
        assert rejected.status == ActionStatus.REJECTED
        print("✓ Scénario 4 (rejet) : OK")

        # === Scénario 5 : double confirmation refusée ===
        result_again = service2.confirm_action(user.id, action_id)
        assert "error" in result_again
        print(f"✓ Scénario 5 (double confirm bloqué) : {result_again['error']}")

        # === Scénario 6 : multi-tools en lecture, plusieurs itérations ===
        scripted_llm4 = ScriptedLLM([
            # Tour 1 : appelle get_spending_by_category
            ChatResponse(
                content="",
                tool_calls=[
                    ToolCall(
                        id="call_4",
                        name="get_spending_by_category",
                        arguments_json="{}",
                    ),
                ],
            ),
            # Tour 2 : appelle list_transactions pour creuser
            ChatResponse(
                content="",
                tool_calls=[
                    ToolCall(
                        id="call_5",
                        name="list_transactions",
                        arguments_json='{"search": "carrefour", "limit": 10}',
                    ),
                ],
            ),
            # Tour 3 : synthèse
            ChatResponse(
                content="Tu as dépensé environ 42 € chez Carrefour ce mois-ci.",
            ),
        ])
        service4 = AgentService(db, scripted_llm4)
        turn4 = await service4.run_turn(
            user.id, messages=[{"role": "user", "content": "Combien j'ai dépensé chez Carrefour ?"}]
        )
        assert turn4.iterations == 3
        assert "Carrefour" in turn4.content
        # 2 itérations avec 2 messages chacune (assistant+tool) + 1 message final = 5
        assert len(turn4.new_messages) == 5, f"new_messages KO : {len(turn4.new_messages)}"
        print("✓ Scénario 6 (multi-tools) : OK")
        print(f"   Iterations : {turn4.iterations}, messages : {len(turn4.new_messages)}")

    print("\n🎉 Tests agent : OK")


if __name__ == "__main__":
    asyncio.run(main())
