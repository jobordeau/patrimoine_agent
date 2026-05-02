"""Abstraction client LLM avec deux backends interchangeables.

- OllamaClient : appelle un Ollama local (gratuit, 0 fuite de données).
- OpenRouterClient : appelle un modèle cloud (Claude, GPT, Gemini, etc.)
  via OpenRouter (un seul SDK, accès à tous les providers).

Les deux exposent la même méthode `chat(messages, tools)` et renvoient
un `ChatResponse` uniforme. Le service agent ne sait pas quel backend
est derrière — c'est ce qui permet le swap depuis la config.

Format des messages et tools : conforme au standard OpenAI / OpenAI-compatible.
- messages : [{"role": "system|user|assistant|tool", "content": "...", ...}]
- tools : list[{"type": "function", "function": {...}}]
- tool_calls dans la réponse : [{"id": "...", "type": "function", "function": {"name": "...", "arguments": "json string"}}]

Cette compat est ce qui permet de mettre Ollama et OpenRouter sous la
même interface — les deux suivent le même format de tool calling.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any

import httpx

from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)


@dataclass
class ToolCall:
    """Un appel de tool décidé par le LLM."""

    id: str
    name: str
    arguments_json: str


@dataclass
class ChatResponse:
    """Réponse uniforme du LLM, peu importe le backend."""

    content: str = ""
    tool_calls: list[ToolCall] = field(default_factory=list)
    model: str = ""
    finish_reason: str = ""

    @property
    def has_tool_calls(self) -> bool:
        return bool(self.tool_calls)


class LLMClient(ABC):
    """Interface commune."""

    @property
    @abstractmethod
    def model_name(self) -> str: ...

    @abstractmethod
    async def chat(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
        temperature: float = 0.3,
    ) -> ChatResponse:
        ...


class OllamaClient(LLMClient):
    """Client Ollama local.

    Ollama expose une API OpenAI-compatible sur /v1/chat/completions
    depuis la version 0.4. Si l'utilisateur a une version plus ancienne,
    il devra mettre à jour Ollama.

    Modèles recommandés (avec support tool calling) :
    - qwen2.5:14b (~9 Go RAM, très bon)
    - llama3.1:8b (~5 Go, plus léger)
    - mistral-nemo:12b (~7 Go)
    """

    def __init__(self, host: str | None = None, model: str | None = None):
        self.host = (host or settings.ollama_host).rstrip("/")
        self._model = model or settings.ollama_model

    @property
    def model_name(self) -> str:
        return f"ollama/{self._model}"

    async def chat(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
        temperature: float = 0.3,
    ) -> ChatResponse:
        payload: dict[str, Any] = {
            "model": self._model,
            "messages": messages,
            "temperature": temperature,
            "stream": False,
        }
        if tools:
            payload["tools"] = tools

        url = f"{self.host}/v1/chat/completions"
        async with httpx.AsyncClient(timeout=120.0) as client:
            try:
                resp = await client.post(url, json=payload)
                resp.raise_for_status()
            except httpx.ConnectError as exc:
                raise RuntimeError(
                    f"Impossible de joindre Ollama sur {self.host}. "
                    f"Lance `ollama serve` et vérifie que le modèle "
                    f"{self._model} est installé (`ollama pull {self._model}`)."
                ) from exc
            except httpx.HTTPStatusError as exc:
                raise RuntimeError(
                    f"Ollama a renvoyé une erreur : {exc.response.status_code} "
                    f"{exc.response.text[:300]}"
                ) from exc

        data = resp.json()
        return _parse_openai_compatible_response(data)


class OpenRouterClient(LLMClient):
    """Client OpenRouter — accès unifié à Claude, GPT, Gemini, etc.

    OpenRouter est un proxy gratuit (avec marge sur les requêtes) qui
    expose tous les LLM cloud via une API OpenAI-compatible. Tu paies
    au token consommé, environ 1-5€/mois en usage perso modéré.

    Inscription : https://openrouter.ai → générer une clé API → la mettre
    dans .env (OPENROUTER_API_KEY).
    """

    BASE_URL = "https://openrouter.ai/api/v1"

    def __init__(self, api_key: str | None = None, model: str | None = None):
        self.api_key = api_key or settings.openrouter_api_key
        self._model = model or settings.openrouter_model
        if not self.api_key:
            raise ValueError(
                "OPENROUTER_API_KEY non configuré. "
                "Inscris-toi sur https://openrouter.ai et ajoute la clé dans .env."
            )

    @property
    def model_name(self) -> str:
        return self._model

    async def chat(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
        temperature: float = 0.3,
    ) -> ChatResponse:
        payload: dict[str, Any] = {
            "model": self._model,
            "messages": messages,
            "temperature": temperature,
        }
        if tools:
            payload["tools"] = tools

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
            # OpenRouter recommande ces headers pour l'attribution.
            "HTTP-Referer": "https://localhost/patrimoine",
            "X-Title": "Patrimoine Local",
        }

        async with httpx.AsyncClient(timeout=120.0) as client:
            resp = await client.post(
                f"{self.BASE_URL}/chat/completions", json=payload, headers=headers
            )
            try:
                resp.raise_for_status()
            except httpx.HTTPStatusError as exc:
                raise RuntimeError(
                    f"OpenRouter a renvoyé une erreur : {exc.response.status_code} "
                    f"{exc.response.text[:300]}"
                ) from exc

        return _parse_openai_compatible_response(resp.json())


def _parse_openai_compatible_response(data: dict[str, Any]) -> ChatResponse:
    """Parse la réponse au format OpenAI (utilisé par Ollama et OpenRouter).

    Format attendu :
    {
        "model": "...",
        "choices": [{
            "message": {
                "role": "assistant",
                "content": "..." (peut être null si tool_calls),
                "tool_calls": [{"id": "...", "type": "function",
                                "function": {"name": "...", "arguments": "json"}}]
            },
            "finish_reason": "stop|tool_calls|..."
        }]
    }
    """
    if not data.get("choices"):
        raise RuntimeError(f"Réponse LLM vide ou malformée : {data}")

    choice = data["choices"][0]
    message = choice["message"]

    tool_calls: list[ToolCall] = []
    for tc in message.get("tool_calls") or []:
        fn = tc.get("function") or {}
        # Arguments peuvent être string (standard) ou dict (certaines impls).
        args = fn.get("arguments", "{}")
        if isinstance(args, dict):
            import json
            args = json.dumps(args)
        tool_calls.append(
            ToolCall(
                id=tc.get("id") or f"call_{len(tool_calls)}",
                name=fn.get("name", ""),
                arguments_json=args,
            )
        )

    return ChatResponse(
        content=message.get("content") or "",
        tool_calls=tool_calls,
        model=data.get("model", ""),
        finish_reason=choice.get("finish_reason", ""),
    )


def get_llm_client() -> LLMClient:
    """Factory : renvoie le client LLM selon la config (`LLM_MODE` dans .env)."""
    if settings.llm_mode == "cloud":
        return OpenRouterClient()
    return OllamaClient()
