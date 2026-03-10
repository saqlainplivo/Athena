# Plivo Support Intelligence

AI-powered support ticket analytics and RAG query platform. Transforms Zendesk ticket exports into an interactive intelligence dashboard with chart-generating AI assistant.

## Architecture

```
┌────────────┐     ┌──────────────────────────────────────────────────┐
│   React    │     │                  FastAPI Backend                  │
│  Frontend  │────▶│                                                  │
│  (Vite)    │     │  ┌─────────┐  ┌──────────┐  ┌───────────────┐  │
│            │     │  │ Upload  │  │   Chat   │  │  Analytics    │  │
│ Dashboard  │     │  │   API   │  │   API    │  │     API       │  │
│ AI Chat    │     │  └────┬────┘  └────┬─────┘  └───────┬───────┘  │
│ Upload     │     │       │            │                │          │
└────────────┘     │  ┌────▼────────────▼────────────────▼───────┐  │
                   │  │              LangGraph Pipelines          │  │
                   │  │  Ingestion: CSV → Chunk → Embed → Index  │  │
                   │  │  RAG: Classify → Retrieve → Synthesize   │  │
                   │  └────┬─────────┬──────────┬───────────────┘  │
                   │       │         │          │                   │
                   └───────┼─────────┼──────────┼───────────────────┘
                           │         │          │
                  ┌────────▼──┐ ┌────▼───┐ ┌───▼────┐
                  │ PostgreSQL│ │ Qdrant │ │ Redis  │
                  │ (tickets, │ │(vectors│ │(cache, │
                  │  metadata)│ │ store) │ │memory) │
                  └───────────┘ └────────┘ └────────┘

LLM Layer:
  Primary:  OpenAI GPT-4o (reasoning, chart generation)
  Fallback: Groq LLaMA-3.3-70b (fast inference)
  Embed:    NVIDIA NIM nv-embedqa-e5-v5 (1024-dim)
  Rerank:   NVIDIA NIM nv-rerankqa-mistral-4b-v3
```

## Quick Start

```bash
# 1. Configure API keys
cp .env.example .env
# Edit .env with your OPENAI_API_KEY, GROQ_API_KEY, NVIDIA_NIM_API_KEY

# 2. Place your Zendesk CSV export in the data/ folder
cp /path/to/Zendesk_tix.csv data/Zendesk_tix.csv

# 3. Launch all services
docker compose up -d --build

# 4. Run database migrations
docker compose exec backend alembic upgrade head

# 5. Open the app
open http://localhost:3000

# 6. Click "Ingest Zendesk Tickets" to start the pipeline
# 7. Explore the Dashboard and ask questions in AI Chat
```

## API Keys Required

| Key | Service | Purpose |
|-----|---------|---------|
| `OPENAI_API_KEY` | OpenAI | GPT-4o reasoning + embedding fallback |
| `GROQ_API_KEY` | Groq | LLaMA-3.3-70b fast inference fallback |
| `NVIDIA_NIM_API_KEY` | NVIDIA NIM | Embeddings + reranking |

## Weekly Update Flow

Upload a new CSV each week. The system automatically:

1. **Hash-diffs** every row against PostgreSQL — detects new vs changed vs unchanged
2. **Only re-embeds** changed tickets — no redundant processing
3. **Runs DriftGuard** — checks for embedding model drift, schema changes, distribution shifts
4. **Rebuilds aggregate chunks** — product summaries, agent summaries, monthly rollups
5. **Invalidates caches** — dashboard and chat results refresh automatically

Zero downtime. No full re-index needed.

## Key Features

### Ingestion Pipeline
- Incremental CSV ingestion with SHA-256 hash deduplication
- 3 chunking strategies: atomic, field-grouped, thematic aggregates
- Dual embedding backend (NVIDIA NIM primary, OpenAI fallback)
- DriftGuard quality checks on every run
- Real-time progress via SSE streaming

### RAG Query Engine
- Smart query router: TEXT, CHART (bar/line/pie/scatter), TABLE, HYBRID
- Hybrid retrieval: dense vector + BM25 sparse + NVIDIA NIM reranking
- Reciprocal Rank Fusion for result merging
- Chart spec generation from retrieved context
- 10-turn Redis conversation memory

### Dashboard
- KPI overview: total tickets, avg resolution, CSAT, open count
- Product breakdown, issue types, agent performance
- Time series trends, shift distribution, resolution histogram
- Sortable ticket table with status/priority badges
- Global product/date/assignee filters

### AI Chat
- Natural language queries with context-aware responses
- Inline chart rendering from AI-generated specifications
- Table results for listing queries
- Citation tracking with expandable source snippets
- Suggested prompts based on common analytics questions

## Services

| Service | Port | Description |
|---------|------|-------------|
| Frontend | 3000 | React dashboard |
| Backend | 8000 | FastAPI server |
| Qdrant | 6333 | Vector database |
| PostgreSQL | 5432 | Relational database |
| Redis | 6379 | Cache + message broker |
| Flower | 5555 | Celery task monitoring |

## API Endpoints

### Upload & Pipeline
- `POST /api/ingest` — Ingest default CSV (`data/Zendesk_tix.csv`), trigger pipeline
- `POST /api/upload` — Upload a custom CSV, trigger pipeline
- `GET /api/pipeline/status/{run_id}` — Poll pipeline progress
- `GET /api/pipeline/stream/{run_id}` — SSE pipeline events

### Chat
- `POST /api/chat` — RAG query with intent routing
- `DELETE /api/chat/{session_id}` — Clear conversation

### Analytics
- `GET /api/analytics/overview` — KPI summary
- `GET /api/analytics/product-breakdown` — By product
- `GET /api/analytics/issue-types` — Top issues
- `GET /api/analytics/agent-performance` — Per-agent stats
- `GET /api/analytics/time-series` — Monthly trends
- `GET /api/analytics/shift-distribution` — By shift
- `GET /api/analytics/tier-breakdown` — By support tier
- `GET /api/analytics/resolution-buckets` — Resolution histogram
- `GET /api/analytics/satisfaction` — CSAT distribution
- `GET /api/analytics/recent-tickets` — Latest tickets table

## Project Structure

```
Athena/
├── backend/
│   ├── app/
│   │   ├── api/            # FastAPI route handlers
│   │   │   ├── analytics.py
│   │   │   ├── chat.py
│   │   │   └── upload.py
│   │   ├── models/         # SQLAlchemy models + Pydantic schemas
│   │   │   ├── database.py
│   │   │   └── schemas.py
│   │   ├── pipeline/       # Ingestion pipeline (LangGraph)
│   │   │   ├── orchestrator.py   # LangGraph state graph
│   │   │   ├── ingestion.py      # CSV parsing + deduplication
│   │   │   ├── chunker.py        # 3 chunking strategies
│   │   │   ├── embedder.py       # NVIDIA/OpenAI dual embedding
│   │   │   ├── indexer.py        # Qdrant upsert
│   │   │   └── drift_guard.py    # Quality checks
│   │   ├── rag/            # RAG query pipeline (LangGraph)
│   │   │   ├── graph.py          # Query pipeline state graph
│   │   │   ├── router.py         # Intent classification
│   │   │   ├── retriever.py      # Hybrid retrieval + RRF
│   │   │   ├── reranker.py       # NVIDIA NIM reranker
│   │   │   ├── synthesizer.py    # LLM answer generation
│   │   │   ├── chart_generator.py
│   │   │   └── memory.py         # Redis conversation memory
│   │   ├── workers/        # Celery async tasks
│   │   ├── config.py
│   │   └── main.py
│   ├── alembic/            # Database migrations
│   ├── Dockerfile
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── components/     # React components
│   │   │   ├── chat/       # AI chat panel + message bubbles
│   │   │   ├── dashboard/  # Charts, KPIs, tables
│   │   │   └── upload/     # CSV upload + pipeline progress
│   │   ├── store/          # Zustand global state
│   │   └── App.jsx
│   ├── Dockerfile
│   └── package.json
├── data/                   # CSV data files (gitignored)
│   └── Zendesk_tix.csv
├── docker-compose.yml
├── .env.example
└── README.md
```

## Tech Stack

| Layer | Technology |
|-------|-----------|
| Frontend | React 18, Vite, TailwindCSS, Recharts, Zustand |
| Backend | FastAPI, SQLAlchemy (async), Pydantic |
| Orchestration | LangGraph (ingestion + RAG pipelines) |
| Vector DB | Qdrant (cosine similarity, payload indexes) |
| Database | PostgreSQL 15 (tickets, hashes, pipeline runs) |
| Cache/Broker | Redis 7 (Celery broker, conversation memory, cache) |
| Task Queue | Celery (async pipeline execution) |
| LLMs | OpenAI GPT-4o, Groq LLaMA-3.3-70b |
| Embeddings | NVIDIA NIM nv-embedqa-e5-v5 (primary), OpenAI text-embedding-3-large (fallback) |
| Reranking | NVIDIA NIM nv-rerankqa-mistral-4b-v3 |
| Containerization | Docker Compose (7 services) |
