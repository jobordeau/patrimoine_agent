# Patrimoine

Application personnelle de gestion et croissance du patrimoine, **local-first**, avec agent IA.

## Vision

- **100% local** : tes données restent chez toi, base chiffrée at-rest.
- **Zéro import manuel à terme** : phase 1 en CSV (bootstrap rapide), phase 2 via GoCardless DSP2 (gratuit).
- **Agent IA swappable** : LLM local (Ollama) ou cloud (OpenRouter), exposé via MCP.
- **Multi-plateforme** : Web (Next.js), iOS (SwiftUI), sync via serveur perso.

## Architecture

```
┌────────────────────────────────────────┐
│  Clients : Web (Next.js) + iOS native  │
└────────────────┬───────────────────────┘
                 │ REST + WebSocket
┌────────────────▼───────────────────────┐
│  Backend Python : FastAPI              │
│  ├── API REST                          │
│  ├── SQLite + SQLCipher (chiffré)      │
│  ├── Importers (CSV, OFX, GoCardless)  │
│  ├── Jobs (sync, alertes)              │
│  └── MCP Server (agent IA)             │
└────────────────┬───────────────────────┘
                 │ MCP
┌────────────────▼───────────────────────┐
│  LLM : Ollama (local) ou OpenRouter    │
└────────────────────────────────────────┘
```

## Stack

- **Python 3.12** + FastAPI + SQLAlchemy 2.0 + Pydantic v2
- **SQLite + SQLCipher** pour la persistance chiffrée
- **Polars** pour les calculs de séries temporelles
- **APScheduler** pour les jobs de fond
- **MCP SDK** (officiel Anthropic) pour exposer données et tools à l'agent
- **Next.js 15** + Tailwind + shadcn/ui (frontend, à venir)

## Roadmap

| Phase | Durée | Contenu |
|-------|-------|---------|
| 1 | 6 sem. | Backend, DB chiffrée, import CSV, dashboard web |
| 2 | 3 sem. | GoCardless DSP2, sync auto quotidienne |
| 3 | 4 sem. | MCP server, agent IA, mode write avec confirmation |
| 4 | 8-12 sem. | iOS natif, sync entre appareils |
| 5 | ongoing | Alertes avancées, fiscal FR, projections Monte Carlo |

## Setup

```bash
cd backend
python -m venv .venv
source .venv/bin/activate  # ou .venv\Scripts\activate sous Windows
pip install -r requirements.txt
cp .env.example .env       # éditer pour mettre une vraie passphrase
python -m app.scripts.init_db
uvicorn app.main:app --reload
```

API docs auto-générées sur http://localhost:8000/docs
