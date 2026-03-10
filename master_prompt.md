
# BUILD: Plivo Support Intelligence Platform — Full-Stack RAG Analytics Application

## Mission

Build a **production-grade, full-stack analytics and AI intelligence platform** for Plivo support ticket data. This is NOT a toy chatbot. It is a weekly-updated RAG pipeline + semantic analytics engine + chart-generating AI assistant that behaves like a senior data analyst embedded in a BI tool.

The system must handle:
- Weekly CSV uploads that **incrementally update** the knowledge base without reprocessing everything
- A **smart query router** that decides: does this need a text answer, a chart, a table, or a combined response?
- An AI assistant powered by **OpenAI GPT-4o** (primary), **Groq LLaMA 3** (fallback/speed), **NVIDIA NIM** (embeddings/reranking)
- A **vector database** (Qdrant) storing semantically chunked, richly metadata-tagged ticket records
- A **React + FastAPI** full-stack app with a real BI-grade dashboard

---

## Tech Stack

### Backend
- **Python 3.11+** with **FastAPI**
- **LangChain** + **LangGraph** for the agentic RAG pipeline
- **OpenAI GPT-4o** — primary LLM for reasoning and chart spec generation
- **Groq LLaMA-3.3-70b** — high-speed fallback and sub-queries
- **NVIDIA NIM `nvidia/nv-embedqa-e5-v5`** — embeddings (or `text-embedding-3-large` as fallback)
- **Qdrant** (Docker) — vector store with payload filtering
- **Redis** — query result caching + session memory
- **PostgreSQL** — structured ticket metadata for SQL-backed filters
- **Celery + Redis** — async background pipeline processing
- **Pandas** — data wrangling
- **Tiktoken** — accurate token-aware chunking

### Frontend
- **React 18** + **Vite**
- **Recharts** — chart rendering
- **TailwindCSS** — styling
- **React Query** — data fetching + cache
- **Zustand** — global state

### Infrastructure
- **Docker Compose** — orchestrates all services
- **Alembic** — DB migrations
- `.env` file — all secrets

---

## Complete Directory Structure

```
plivo-intelligence/
├── docker-compose.yml
├── .env.example
├── README.md
│
├── backend/
│   ├── Dockerfile
│   ├── requirements.txt
│   ├── alembic/
│   │   ├── env.py
│   │   └── versions/
│   │       └── 001_initial.py
│   ├── app/
│   │   ├── main.py                    # FastAPI app entry point
│   │   ├── config.py                  # Settings via pydantic-settings
│   │   ├── dependencies.py            # DI: db, vector store, llm clients
│   │   │
│   │   ├── api/
│   │   │   ├── __init__.py
│   │   │   ├── upload.py              # POST /api/upload — CSV ingestion trigger
│   │   │   ├── chat.py                # POST /api/chat — main query endpoint
│   │   │   ├── analytics.py           # GET /api/analytics/* — precomputed stats
│   │   │   └── pipeline_status.py     # GET /api/pipeline/status — task polling
│   │   │
│   │   ├── pipeline/
│   │   │   ├── __init__.py
│   │   │   ├── orchestrator.py        # LangGraph pipeline graph definition
│   │   │   ├── ingestion.py           # CSV parsing + deduplication logic
│   │   │   ├── chunker.py             # Semantic chunking strategies
│   │   │   ├── embedder.py            # NVIDIA NIM / OpenAI embedding calls
│   │   │   ├── indexer.py             # Qdrant upsert with metadata payloads
│   │   │   └── drift_guard.py         # Embedding drift detection + alerts
│   │   │
│   │   ├── rag/
│   │   │   ├── __init__.py
│   │   │   ├── graph.py               # LangGraph agentic RAG definition
│   │   │   ├── router.py              # Query intent classifier (text/chart/table/hybrid)
│   │   │   ├── retriever.py           # Hybrid retrieval: vector + BM25 + reranker
│   │   │   ├── reranker.py            # NVIDIA NIM reranking
│   │   │   ├── synthesizer.py         # LLM answer generation with citations
│   │   │   ├── chart_generator.py     # Converts LLM output → chart spec JSON
│   │   │   └── memory.py              # Redis-backed conversation memory
│   │   │
│   │   ├── models/
│   │   │   ├── __init__.py
│   │   │   ├── ticket.py              # SQLAlchemy ORM models
│   │   │   └── schemas.py             # Pydantic request/response schemas
│   │   │
│   │   ├── services/
│   │   │   ├── __init__.py
│   │   │   ├── analytics_service.py   # Precomputed analytics from PostgreSQL
│   │   │   └── cache_service.py       # Redis caching layer
│   │   │
│   │   └── workers/
│   │       ├── __init__.py
│   │       └── celery_app.py          # Celery tasks for async pipeline
│   │
├── frontend/
│   ├── Dockerfile
│   ├── package.json
│   ├── vite.config.js
│   ├── tailwind.config.js
│   ├── index.html
│   └── src/
│       ├── main.jsx
│       ├── App.jsx
│       ├── store/
│       │   └── useStore.js            # Zustand global state
│       ├── hooks/
│       │   ├── useChat.js             # Chat API hook with streaming
│       │   └── useAnalytics.js        # Analytics data fetching
│       ├── components/
│       │   ├── layout/
│       │   │   ├── Sidebar.jsx
│       │   │   ├── Header.jsx
│       │   │   └── Layout.jsx
│       │   ├── upload/
│       │   │   ├── CSVUploader.jsx    # Drag-drop uploader with pipeline status
│       │   │   └── PipelineStatus.jsx # Real-time pipeline progress tracker
│       │   ├── dashboard/
│       │   │   ├── KPIGrid.jsx
│       │   │   ├── ChartPanel.jsx     # Renders chart specs from AI responses
│       │   │   ├── OverviewTab.jsx
│       │   │   ├── ProductsTab.jsx
│       │   │   ├── AgentsTab.jsx
│       │   │   └── TicketsTable.jsx
│       │   └── chat/
│       │       ├── ChatPanel.jsx      # Main chat UI
│       │       ├── MessageBubble.jsx  # Renders text + embedded charts
│       │       ├── ChartMessage.jsx   # Chart rendered inside chat message
│       │       └── SuggestedPrompts.jsx
│       └── pages/
│           ├── Dashboard.jsx
│           └── Upload.jsx
```

---

## Implementation Instructions — Build Each File

### STEP 1: Infrastructure Setup

**`docker-compose.yml`** — Define these services:
```yaml
services:
  backend:       # FastAPI on port 8000
  frontend:      # React/Vite on port 3000
  qdrant:        # Vector DB on port 6333 (image: qdrant/qdrant)
  postgres:      # PostgreSQL 15 on port 5432
  redis:         # Redis 7 on port 6379
  celery_worker: # Same backend image, command: celery -A app.workers.celery_app worker
  flower:        # Celery monitoring on port 5555
```
All services on a shared `plivo_net` bridge network. Use named volumes for qdrant, postgres, redis data persistence.

---

**`.env.example`:**
```env
# LLM APIs
OPENAI_API_KEY=sk-...
GROQ_API_KEY=gsk_...
NVIDIA_NIM_API_KEY=nvapi-...

# Models
OPENAI_MODEL=gpt-4o
OPENAI_EMBEDDING_MODEL=text-embedding-3-large
GROQ_MODEL=llama-3.3-70b-versatile
NVIDIA_EMBEDDING_MODEL=nvidia/nv-embedqa-e5-v5
NVIDIA_RERANKER_MODEL=nvidia/nv-rerankqa-mistral-4b-v3

# Infra
POSTGRES_URL=postgresql://plivo:plivo@postgres:5432/plivo_intelligence
QDRANT_URL=http://qdrant:6333
REDIS_URL=redis://redis:6379/0
QDRANT_COLLECTION=plivo_tickets

# Pipeline
CHUNK_SIZE=512
CHUNK_OVERLAP=64
EMBEDDING_BATCH_SIZE=32
EMBEDDING_DIM=1024
SIMILARITY_TOP_K=20
RERANKER_TOP_K=6
```

---

### STEP 2: Backend — Pipeline (`app/pipeline/`)

#### `ingestion.py`

Implement `CSVIngestionPipeline` class with:

```python
class CSVIngestionPipeline:
    """
    Handles incremental CSV ingestion with deduplication.
    
    Strategy: Hash each row (excluding updated_at) → check against 
    PostgreSQL `ticket_hashes` table → only process NEW or CHANGED rows.
    This prevents re-embedding unchanged tickets on weekly updates.
    """
    
    async def ingest(self, file_path: str, run_id: str) -> IngestionResult:
        # 1. Parse CSV with pandas, normalize column names
        # 2. For each row: compute sha256 of key fields
        # 3. Query postgres: SELECT ticket_id FROM ticket_hashes WHERE hash = ?
        # 4. Separate into: new_tickets, updated_tickets, unchanged_tickets
        # 5. Emit progress events via Redis pub/sub for SSE streaming
        # 6. Return IngestionResult(new=N, updated=M, skipped=K, total=T)
        pass

    def normalize_row(self, row: dict) -> dict:
        """
        Normalize a raw CSV row into a clean ticket dict.
        Map ALL column names from the Plivo CSV format to clean field names.
        Handle nulls, type coercion, date parsing.
        Fields to extract:
        - id, requester, requester_email, requester_domain
        - assignee, group, subject, tags, status, priority
        - product, issue_type, country, region, shift
        - customer_segment, support_tier, satisfaction_score
        - created_at, solved_at, first_reply_minutes, full_resolution_minutes
        - agent_wait_minutes, requester_wait_minutes
        - carrier_ticket, organization, revenue_tier, risk_status
        - all other relevant classification fields
        """
        pass
```

---

#### `chunker.py`

Implement `TicketChunker` with **three chunking strategies**:

```python
class TicketChunker:
    """
    Produces semantically rich text chunks from ticket data.
    
    Strategy A — ATOMIC: One chunk per ticket (for small tickets <256 tokens).
    Strategy B — FIELD-GROUP: Group related fields into logical chunks per ticket.
    Strategy C — AGGREGATE: Thematic chunks grouping tickets by product/issue/region.
    
    ALL chunks must have rich metadata payloads for filtered retrieval.
    """

    def chunk_ticket_atomic(self, ticket: dict) -> List[Chunk]:
        """
        Creates a single dense narrative chunk per ticket.
        
        Template:
        'Ticket #{id} | {product} | {issue_type} | {priority}
        Customer: {org} ({segment}) | Assignee: {assignee} ({group})
        Created: {created_at} | Resolved in: {resolution_hours}h | CSAT: {satisfaction}
        Region: {shift} | Country: {country} | Carrier ticket: {carrier_ticket}
        Issue summary: {subject}
        Tags: {top_10_tags}
        Resolution path: First reply in {first_reply_h}h, full resolution {full_res_h}h.
        Agent wait: {agent_wait_h}h | Customer wait: {customer_wait_h}h'
        
        Metadata payload (stored in Qdrant, used for filtered retrieval):
        {
          ticket_id, product, issue_type, priority, status, shift, country,
          assignee, group, segment, satisfaction, created_month, resolution_hours,
          first_reply_hours, carrier_ticket, risk_status, revenue_tier, org
        }
        """
        pass

    def chunk_ticket_field_groups(self, ticket: dict) -> List[Chunk]:
        """
        Creates 3-4 focused chunks per ticket for rich multi-aspect retrieval.
        Chunk 1: Identity + classification (product, issue, priority, segment)
        Chunk 2: Timing + SLA (resolution time, first reply, wait times, CSAT)  
        Chunk 3: Routing + assignment (assignee, group, tier, shift, escalations)
        Chunk 4: Context (tags, country, carrier, subject detail)
        """
        pass

    def chunk_aggregate_themes(self, tickets: List[dict]) -> List[Chunk]:
        """
        Creates thematic summary chunks:
        - One chunk per product summarizing all tickets for that product
        - One chunk per assignee summarizing their performance
        - One chunk per month summarizing volume/CSAT trends
        - One chunk per issue_type summarizing patterns
        
        These allow the retriever to find high-level pattern answers
        without scanning individual ticket chunks.
        """
        pass

    def select_strategy(self, ticket: dict) -> str:
        """
        Route tickets to chunking strategy:
        - Tickets with resolution_hours > 72: always field_groups (complex)
        - Tickets with < 100 tokens of content: atomic
        - Default: field_groups + aggregate
        """
        pass
```

---

#### `embedder.py`

```python
class EmbeddingService:
    """
    Dual embedding backend with automatic fallback.
    Primary: NVIDIA NIM (nvidia/nv-embedqa-e5-v5, dim=1024)
    Fallback: OpenAI text-embedding-3-large (dim=3072, truncated to 1024)
    
    IMPORTANT: Use the SAME model for indexing and querying always.
    Store which model was used per chunk in metadata.
    On weekly updates, detect if embedding model changed → trigger full re-embed.
    """
    
    async def embed_batch(self, texts: List[str], model: str = "nvidia") -> List[List[float]]:
        """
        Batch embed with retry logic, rate limit handling, and progress tracking.
        Batch size from config (default 32).
        Log embedding cost estimate per run.
        """
        pass

    async def embed_query(self, text: str) -> List[float]:
        """Single query embedding — always synchronous path."""
        pass

    def detect_drift(self, old_sample_embeddings: List, new_sample_embeddings: List) -> float:
        """
        Cosine similarity between old vs new embeddings of same texts.
        If average similarity < 0.85, flag for full re-embed.
        Called by drift_guard.py on each weekly update.
        """
        pass
```

---

#### `indexer.py`

```python
class QdrantIndexer:
    """
    Manages Qdrant collection with full metadata payload storage.
    
    Collection config:
    - Vector size: 1024 (NVIDIA NIM)
    - Distance: Cosine
    - Payload indexes on: product, issue_type, assignee, shift, 
                          created_month, satisfaction, priority, segment
    
    Upsert strategy: use ticket_id + chunk_index as point ID (deterministic UUID from hash).
    This allows idempotent upserts — running the same CSV twice is safe.
    """
    
    async def ensure_collection(self):
        """Create collection if not exists with proper config and payload indexes."""
        pass

    async def upsert_chunks(self, chunks: List[Chunk], embeddings: List[List[float]]):
        """
        Upsert with deduplication. Compute point_id as UUID5(ticket_id + chunk_index).
        This makes re-ingestion idempotent.
        """
        pass

    async def delete_stale(self, ticket_ids: List[str]):
        """Delete all chunks for given ticket IDs (used when ticket is updated)."""
        pass
```

---

#### `drift_guard.py`

```python
class DriftGuard:
    """
    Prevents RAG quality degradation across weekly updates.
    
    Checks performed on each pipeline run:
    1. Embedding model drift: compare embeddings of 50 fixed reference texts
    2. Schema drift: detect new/missing columns in CSV vs expected schema
    3. Distribution drift: compare product/issue distributions vs baseline
    4. Chunk count sanity: alert if total chunks change by > 30%
    
    Actions:
    - WARN: Log warning, continue with incremental update
    - RE_EMBED: Trigger full collection re-embed (model changed)
    - BLOCK: Halt pipeline, notify operator (schema incompatible)
    """
    
    REFERENCE_TEXTS = [
        "10DLC campaign registration failed",
        "Voice call quality issue United Kingdom carrier",
        "Sender ID registration Philippines international SMS",
        "Port out request unauthorized phone number",
        "Billing refund request incorrect charges",
        # ... add 45 more representative texts
    ]
    
    async def run_checks(self, new_df: pd.DataFrame, run_id: str) -> DriftReport:
        pass
```

---

#### `orchestrator.py` — LangGraph Pipeline

```python
"""
Define the ingestion pipeline as a LangGraph StateGraph.

Nodes:
1. validate_csv        → check schema, required columns, data types
2. detect_changes      → hash-based deduplication vs PostgreSQL
3. normalize_data      → clean, type-coerce, compute derived fields
4. chunk_documents     → run all 3 chunking strategies
5. embed_documents     → batch embed with NVIDIA NIM
6. drift_check         → run DriftGuard checks
7. upsert_vectors      → push to Qdrant
8. update_postgres     → upsert ticket records + update hashes
9. rebuild_aggregates  → recompute aggregate summary chunks
10. update_cache       → invalidate Redis cache for affected metrics
11. notify_complete    → publish SSE event "pipeline_complete"

Edges:
- validate_csv → detect_changes (on success) | END (on validation error)
- drift_check → embed_documents (WARN) | rebuild_from_scratch (RE_EMBED) | END (BLOCK)
- All other edges sequential

State:
{
  run_id, file_path, df, new_tickets, updated_tickets, chunks,
  embeddings, drift_report, stats, errors, progress_pct
}

Use async nodes. Emit progress via Redis pub/sub after each node.
"""
```

---

### STEP 3: RAG Layer (`app/rag/`)

#### `router.py` — Query Intent Classifier

```python
class QueryRouter:
    """
    Classifies user queries BEFORE retrieval to determine response strategy.
    Uses GPT-4o with a carefully crafted classification prompt.
    
    Intent categories:
    
    TEXT_ANSWER:
      - Factual: "What was the average resolution time last month?"
      - Comparative: "How does Tier 1 compare to Tier 5 on CSAT?"
      - Diagnostic: "Why are calls failing in the UK?"
      - Trend: "Is delivery issue volume increasing?"
    
    CHART_BAR:
      - "Show me ticket volume by product"
      - "Compare agent workloads"
      - "Bar chart of issue types"
    
    CHART_PIE:
      - "Distribution of tickets by shift"
      - "Satisfaction breakdown"
      - "Product mix pie chart"
    
    CHART_LINE:
      - "Trend of tickets over time"
      - "Resolution time trend by month"
    
    CHART_SCATTER:
      - "Plot first reply vs resolution time"
      - "Scatter of tickets by priority and resolution"
    
    CHART_TABLE:
      - "List all tickets for Kixie"
      - "Show me open tickets assigned to Vedik"
      - "Table of 10DLC registration issues"
    
    HYBRID:
      - "Explain the delivery issue trend and show me a chart"
      - "Why is CSAT low? Also show satisfaction by product"
    
    Classification prompt must extract:
    - intent: one of the above
    - filters: {product?, assignee?, shift?, date_range?, country?, issue_type?}
    - aggregation: {group_by?, metric?, time_period?}
    - chart_config: {x_axis?, y_axis?, title?}
    - needs_retrieval: bool (false for pure SQL-answerable questions)
    """
    
    async def classify(self, query: str, conversation_history: List) -> QueryIntent:
        pass
```

---

#### `retriever.py` — Hybrid Retrieval

```python
class HybridRetriever:
    """
    Implements hybrid retrieval: dense vector search + sparse BM25 + metadata filtering.
    
    Pipeline:
    1. Parse filters from QueryIntent (product, assignee, date_range, etc.)
    2. Build Qdrant filter from structured filters
    3. Dense retrieval: vector similarity search with filter (top_k=20)
    4. Sparse retrieval: BM25 keyword match over ticket subjects/tags (top_k=20)
    5. Reciprocal Rank Fusion: merge both result lists
    6. Rerank: NVIDIA NIM reranker (nv-rerankqa-mistral-4b-v3) → top 6
    7. Return ranked chunks with metadata
    
    For aggregate-type queries (trends, distributions):
    - First check if aggregate summary chunks exist → prefer them
    - Fall back to individual ticket chunks if not sufficient
    
    Qdrant filter building:
    - Exact match: product, assignee, shift, satisfaction, priority
    - Range: created_month (YYYY-MM), resolution_hours
    - Must/Should/MustNot based on query negation detection
    """
    
    async def retrieve(self, query: str, intent: QueryIntent) -> List[RetrievedChunk]:
        pass

    def build_qdrant_filter(self, filters: dict) -> models.Filter:
        pass

    def reciprocal_rank_fusion(self, dense_results, sparse_results, k=60) -> List:
        pass
```

---

#### `graph.py` — LangGraph Agentic RAG

```python
"""
Define the RAG query graph as a LangGraph StateGraph.

State:
{
  query, conversation_history, session_id,
  intent, retrieved_chunks, sql_results,
  answer_text, chart_specs, citations,
  response_type, error
}

Nodes:
1. classify_intent     → QueryRouter.classify()
2. route               → conditional edge based on intent
3. retrieve_context    → HybridRetriever.retrieve() [for TEXT/HYBRID]
4. sql_query           → direct PostgreSQL aggregate for pure metrics
5. synthesize_answer   → GPT-4o with retrieved context → text answer + citations
6. generate_chart_spec → GPT-4o → structured JSON chart spec
7. validate_chart      → ensure chart spec is valid Recharts format
8. format_response     → combine text + charts into final response schema
9. cache_response      → store in Redis with TTL=3600

Conditional routing after classify_intent:
- TEXT_ANSWER → retrieve_context → synthesize_answer → format_response
- CHART_* → retrieve_context → generate_chart_spec → validate_chart → format_response  
- HYBRID → retrieve_context → synthesize_answer → generate_chart_spec → validate_chart → format_response
- CHART_TABLE → sql_query → format_response

The synthesize_answer node prompt must:
- Use ONLY the retrieved context to answer
- Never hallucinate ticket IDs or statistics not in context
- Always cite which chunk/ticket the answer comes from
- Be concise: lead with the direct answer, then explanation
- If context is insufficient, say so explicitly

The generate_chart_spec node prompt must:
- Output ONLY valid JSON matching this schema:
  {
    "chart_type": "bar|line|pie|area|scatter|composed",
    "title": "string",
    "description": "string (1-2 sentences explaining the chart)",
    "data": [...],           // array of objects with consistent keys
    "x_key": "string",      // field name for x-axis
    "y_key": "string",      // field name for y-axis (or "value" for pie)
    "color_key": "string",  // optional, for grouped charts
    "colors": ["#hex", ...],
    "show_legend": bool,
    "show_grid": bool,
    "data_source": "rag|sql|computed"
  }
- Derive data from retrieved chunks or compute from context
- Never invent data not present in context
"""
```

---

#### `synthesizer.py`

```python
SYSTEM_PROMPT = """
You are Plivo Support Intelligence — an expert AI analyst with deep knowledge of 
cloud communications support operations. You have been given retrieved context from 
a vector database of Plivo support tickets.

RULES:
1. Answer ONLY from the provided context. Never invent ticket IDs, statistics, or events.
2. Lead with the direct answer. Explain after.
3. When citing statistics, mention the time period and sample size.
4. Identify patterns, not just facts. Be analytical.
5. If you see anomalies (spike in call failures, unusual resolution times), call them out.
6. For "why" questions, reason through the evidence in context like a senior analyst.
7. Format: use markdown. Bold key numbers. Use bullet points for lists. Keep it tight.
8. At the end, add: "📎 Sources: Ticket #{id}, #{id}..." for the top 3 most relevant.
9. If context is insufficient to answer well, say: "The available context shows X, 
   but to fully answer this I'd need [what's missing]."

Conversation memory: You remember the last 10 turns of this conversation.
Build on previous answers. Don't repeat yourself unnecessarily.
"""
```

---

#### `chart_generator.py`

```python
CHART_GENERATION_PROMPT = """
Based on the user's query and the retrieved context below, generate a chart.

User query: {query}
Intent: {intent}
Suggested chart config: {chart_config_hint}

Retrieved context:
{context}

Generate a JSON chart specification. Requirements:
- Extract or aggregate actual data from the context
- Choose the most appropriate chart type for the data
- Make the chart title specific and descriptive
- Include a "description" field explaining what the chart shows
- Ensure all data values are numbers (not strings)
- Sort data meaningfully (by value desc for bars, chronologically for lines)
- Limit to 15 data points max for readability
- Use this color palette: ["#10B981","#34D399","#6EE7B7","#F59E0B","#EF4444","#8B5CF6","#06B6D4","#EC4899","#FCD34D","#A78BFA"]

Output ONLY the JSON object. No markdown. No explanation.
"""
```

---

#### `memory.py`

```python
class ConversationMemory:
    """
    Redis-backed sliding window conversation memory.
    
    - Stores last 10 message pairs per session_id
    - TTL: 2 hours per session
    - Stores: role, content, timestamp, intent, chart_specs
    - Serializes to JSON in Redis hash
    
    Key format: conv:{session_id}
    """
    
    async def add_turn(self, session_id: str, user_msg: str, assistant_msg: str, metadata: dict):
        pass
    
    async def get_history(self, session_id: str) -> List[dict]:
        pass
    
    async def clear(self, session_id: str):
        pass
```

---

### STEP 4: API Layer (`app/api/`)

#### `upload.py`
```python
@router.post("/upload")
async def upload_csv(
    file: UploadFile,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db)
):
    """
    1. Validate file is CSV, max 50MB
    2. Save to /tmp/uploads/{run_id}.csv
    3. Create pipeline_run record in PostgreSQL (status=PENDING)
    4. Dispatch Celery task: run_ingestion_pipeline.delay(run_id, file_path)
    5. Return {run_id, status: "queued", message: "Pipeline started"}
    """
    pass

@router.get("/pipeline/status/{run_id}")
async def get_pipeline_status(run_id: str):
    """
    Return pipeline run status + progress from PostgreSQL.
    Frontend polls this every 2 seconds to show progress bar.
    Response: {run_id, status, progress_pct, stats, error, started_at, completed_at}
    """
    pass

@router.get("/pipeline/stream/{run_id}")
async def stream_pipeline_status(run_id: str):
    """
    SSE endpoint streaming pipeline progress events.
    Subscribes to Redis pub/sub channel: pipeline:{run_id}
    Events: {type: "progress", node: "chunking", pct: 45, message: "Chunking 234 tickets..."}
    """
    pass
```

#### `chat.py`
```python
@router.post("/chat")
async def chat(request: ChatRequest):
    """
    Main RAG query endpoint.
    
    Request: {query, session_id, filters?: {product?, date_range?, assignee?}}
    
    1. Load conversation history from Redis
    2. Run LangGraph RAG graph
    3. Store turn in memory
    4. Return structured response
    
    Response schema:
    {
      session_id: str,
      query: str,
      intent: str,
      response_type: "text" | "chart" | "hybrid" | "table",
      text_answer: str | null,
      chart_specs: [ChartSpec] | null,  // array for hybrid responses
      table_data: {columns, rows} | null,
      citations: [{ticket_id, relevance_score, snippet}],
      metadata: {model_used, retrieval_time_ms, total_time_ms, chunks_retrieved}
    }
    """
    pass
```

#### `analytics.py`
```python
# Precomputed analytics endpoints (served from PostgreSQL, not RAG)
# These power the static dashboard charts — fast, no LLM needed

@router.get("/analytics/overview")          # KPIs: total, avg resolution, CSAT %
@router.get("/analytics/product-breakdown") # Tickets by product
@router.get("/analytics/issue-types")       # Top issue types with counts
@router.get("/analytics/agent-performance") # Per-agent: count, avg resolution, CSAT
@router.get("/analytics/time-series")       # Monthly volume trend
@router.get("/analytics/shift-distribution")# By shift/region
@router.get("/analytics/tier-breakdown")    # By support tier
@router.get("/analytics/resolution-buckets")# Resolution time histogram
@router.get("/analytics/satisfaction")      # CSAT distribution
@router.get("/analytics/recent-tickets")    # Last 50 tickets for table view

# All endpoints accept optional query params: ?product=&date_from=&date_to=&assignee=
```

---

### STEP 5: PostgreSQL Schema

```sql
-- Migration 001_initial.py (implement with Alembic)

CREATE TABLE pipeline_runs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    run_id VARCHAR UNIQUE NOT NULL,
    status VARCHAR NOT NULL DEFAULT 'PENDING',  -- PENDING/RUNNING/COMPLETE/FAILED
    file_path VARCHAR,
    progress_pct INTEGER DEFAULT 0,
    stats JSONB,          -- {new, updated, skipped, chunks_created, embed_time_s}
    error TEXT,
    drift_report JSONB,
    started_at TIMESTAMPTZ DEFAULT NOW(),
    completed_at TIMESTAMPTZ
);

CREATE TABLE tickets (
    id BIGINT PRIMARY KEY,
    external_id VARCHAR,
    requester VARCHAR,
    requester_email VARCHAR,
    requester_domain VARCHAR,
    assignee VARCHAR,
    group_name VARCHAR,
    subject TEXT,
    tags TEXT[],
    status VARCHAR,
    priority VARCHAR,
    product VARCHAR,
    issue_type VARCHAR,
    country VARCHAR,
    shift VARCHAR,
    segment VARCHAR,
    support_tier VARCHAR,
    satisfaction VARCHAR,
    carrier_ticket BOOLEAN,
    organization VARCHAR,
    risk_status VARCHAR,
    revenue_tier VARCHAR,
    created_at TIMESTAMPTZ,
    updated_at TIMESTAMPTZ,
    solved_at TIMESTAMPTZ,
    first_reply_minutes INTEGER,
    full_resolution_minutes INTEGER,
    agent_wait_minutes INTEGER,
    requester_wait_minutes INTEGER,
    raw_data JSONB,
    ingested_at TIMESTAMPTZ DEFAULT NOW(),
    row_hash VARCHAR NOT NULL
);

CREATE TABLE ticket_hashes (
    ticket_id BIGINT PRIMARY KEY REFERENCES tickets(id),
    row_hash VARCHAR NOT NULL,
    embedding_model VARCHAR NOT NULL,
    chunk_count INTEGER,
    indexed_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX idx_tickets_product ON tickets(product);
CREATE INDEX idx_tickets_assignee ON tickets(assignee);
CREATE INDEX idx_tickets_created_at ON tickets(created_at);
CREATE INDEX idx_tickets_issue_type ON tickets(issue_type);
CREATE INDEX idx_tickets_shift ON tickets(shift);
```

---

### STEP 6: Celery Worker

```python
# workers/celery_app.py

@celery_app.task(bind=True, max_retries=3)
def run_ingestion_pipeline(self, run_id: str, file_path: str):
    """
    Run the full LangGraph ingestion pipeline.
    Update pipeline_run status at each step.
    On failure: update status=FAILED, store error, retry up to 3x.
    On success: update status=COMPLETE, store stats.
    """
    pass
```

---

### STEP 7: Frontend — React + Vite

#### `App.jsx` — Main layout with sidebar navigation

#### `components/upload/CSVUploader.jsx`
```
- Drag-and-drop zone accepting .csv files
- File size validation (max 50MB)
- POST to /api/upload
- On success: show run_id, transition to PipelineStatus
```

#### `components/upload/PipelineStatus.jsx`
```
- Poll /api/pipeline/status/{run_id} every 2 seconds
- OR subscribe to /api/pipeline/stream/{run_id} (SSE)
- Show animated progress bar
- Show current node being processed ("🔍 Detecting changes...", "🧩 Chunking tickets...", "🧠 Embedding...", "📦 Indexing to Qdrant...")
- On COMPLETE: show stats table (new/updated/skipped/chunks) + "View Dashboard" button
- On FAILED: show error with retry button
```

#### `components/dashboard/ChartPanel.jsx`
```
Smart chart renderer that accepts a ChartSpec JSON object and renders the correct Recharts component.

Supported types: BarChart, LineChart, AreaChart, PieChart, ScatterChart, ComposedChart

Props: { spec: ChartSpec, width?: number, height?: number, theme?: 'dark'|'light' }

For each chart type, render with:
- Proper Recharts components
- CartesianGrid with subtle stroke
- Custom tooltip with dark background
- Responsive container
- Legend if spec.show_legend
- Proper axis labels from spec
```

#### `components/chat/ChatPanel.jsx`
```
Full-featured chat interface:
- Message history with auto-scroll
- MessageBubble component:
  - User messages: right-aligned
  - Assistant text: left-aligned, renders markdown
  - If response has chart_specs: render ChartMessage below text
  - If response has table_data: render sortable table
  - Show citations as expandable section
  - Show metadata (model, time) as subtle tooltip
- Input area:
  - Textarea with Shift+Enter for newlines, Enter to send
  - Suggested prompts chips (context-aware, change based on data)
  - Filter dropdowns: Product, Assignee, Date Range, Shift
  - These filters are sent with every query as request body
- Loading state: animated typing indicator
- Clear conversation button
- Export chat as PDF button
```

#### `components/chat/MessageBubble.jsx`
```
Render assistant message content:
- Parse markdown with a markdown renderer
- Bold numbers and percentages
- If chart_specs array exists:
  - Render each ChartPanel inline within the message
  - Add "Download as PNG" button per chart
- If table_data exists: render DataTable component
- Citations section: collapsible, shows ticket IDs and relevance scores
```

#### Suggested prompts (update based on loaded data):
```javascript
const SUGGESTED_PROMPTS = [
  "What's causing the most tickets this month?",
  "Which agent has the best resolution time?",
  "Show me a breakdown of 10DLC issues",
  "Why are delivery rates low for international SMS?",
  "Compare CSAT across product lines",
  "What's the trend in voice call failures?",
  "Which customers generate the most high-priority tickets?",
  "Show resolution time distribution as a chart",
  "What are the top 5 issues for Tier 1 support?",
  "How does EMEA compare to PST shift on resolution speed?"
];
```

---

### STEP 8: Chart Spec to Recharts Mapping

Implement this rendering logic in `ChartPanel.jsx`:

```javascript
const renderChart = (spec) => {
  const commonProps = {
    data: spec.data,
    margin: { top: 10, right: 20, left: 0, bottom: 5 }
  };

  switch (spec.chart_type) {
    case 'bar':
      return (
        <BarChart {...commonProps}>
          <CartesianGrid strokeDasharray="3 3" stroke="#1A3A28" />
          <XAxis dataKey={spec.x_key} tick={{ fill: '#9CA3AF', fontSize: 11 }} />
          <YAxis tick={{ fill: '#9CA3AF', fontSize: 11 }} />
          <Tooltip contentStyle={{ background: '#0A1A12', border: '1px solid #1A3A28', borderRadius: 8 }} />
          {spec.show_legend && <Legend />}
          <Bar dataKey={spec.y_key} fill={spec.colors?.[0] || '#10B981'} radius={[4,4,0,0]}>
            {spec.data.map((_, i) => <Cell key={i} fill={spec.colors?.[i % spec.colors.length] || '#10B981'} />)}
          </Bar>
        </BarChart>
      );
    case 'line': // ...
    case 'area': // ...
    case 'pie':  // ...
    case 'scatter': // ...
    case 'composed': // ...
  }
};
```

---

### STEP 9: Configuration & Secrets

`app/config.py` — Use `pydantic-settings` BaseSettings. Read all values from environment variables defined in `.env`. Include:
- LLM model names and API keys
- Qdrant, PostgreSQL, Redis connection strings
- Pipeline parameters (chunk size, batch size, top-k values)
- Feature flags: `ENABLE_GROQ_FALLBACK`, `ENABLE_NVIDIA_RERANKER`, `ENABLE_SSE_STREAMING`

---

### STEP 10: requirements.txt

```
fastapi==0.111.0
uvicorn[standard]==0.29.0
python-multipart==0.0.9
pydantic-settings==2.2.1
sqlalchemy[asyncio]==2.0.29
asyncpg==0.29.0
alembic==1.13.1
pandas==2.2.1
numpy==1.26.4
tiktoken==0.6.0
langchain==0.2.5
langchain-openai==0.1.9
langchain-community==0.2.5
langgraph==0.1.14
openai==1.30.1
groq==0.8.0
qdrant-client==1.9.1
redis[asyncio]==5.0.4
celery==5.4.0
flower==2.0.1
httpx==0.27.0
python-dotenv==1.0.1
rank-bm25==0.2.2
aiofiles==23.2.1
```

---

### STEP 11: package.json (Frontend)

```json
{
  "dependencies": {
    "react": "^18.3.0",
    "react-dom": "^18.3.0",
    "recharts": "^2.12.7",
    "zustand": "^4.5.2",
    "@tanstack/react-query": "^5.40.0",
    "axios": "^1.7.2",
    "react-markdown": "^9.0.1",
    "react-dropzone": "^14.2.3",
    "tailwindcss": "^3.4.4",
    "lucide-react": "^0.383.0",
    "date-fns": "^3.6.0"
  },
  "devDependencies": {
    "vite": "^5.3.1",
    "@vitejs/plugin-react": "^4.3.1",
    "autoprefixer": "^10.4.19",
    "postcss": "^8.4.39"
  }
}
```

---

## Build Order — Follow This Exactly

1. `docker-compose.yml` + `.env.example` + `README.md`
2. PostgreSQL migrations (Alembic) + SQLAlchemy models
3. Backend pipeline: `ingestion.py` → `chunker.py` → `embedder.py` → `indexer.py` → `drift_guard.py` → `orchestrator.py`
4. RAG layer: `router.py` → `retriever.py` → `synthesizer.py` → `chart_generator.py` → `memory.py` → `graph.py`
5. API layer: `upload.py` → `analytics.py` → `chat.py`
6. Celery worker
7. FastAPI `main.py` wiring everything together
8. Frontend: `store` → `hooks` → `layout` → `dashboard` → `upload` → `chat`
9. Dockerfiles for frontend and backend
10. Final `README.md` with setup instructions

---

## Non-Negotiable Quality Standards

- **No hardcoded secrets** — all via `.env`
- **All async** — use `async/await` throughout FastAPI and SQLAlchemy
- **Error handling** — every API endpoint returns structured `{error, detail, code}` on failure
- **Logging** — use Python `logging` with structured JSON log format at every pipeline node
- **Type hints** — full Pydantic models for all request/response schemas
- **Idempotent ingestion** — running the same CSV twice must produce identical state
- **No semantic drift** — DriftGuard runs on every pipeline execution
- **Chart data from context** — LLM must never fabricate chart data; derive from retrieved chunks
- **Response always structured** — `/api/chat` always returns the full schema even if some fields are null
- **Frontend responsive** — works at 1280px and above
- **Dark theme throughout** — consistent dark analytics aesthetic

---

## README.md Must Include

```markdown
# Plivo Support Intelligence

## Quick Start
1. cp .env.example .env && fill in your API keys
2. docker-compose up -d
3. Open http://localhost:3000
4. Upload your CSV → pipeline runs automatically
5. Ask questions in the AI chat panel

## API Keys Required
- OPENAI_API_KEY (GPT-4o + embeddings fallback)
- GROQ_API_KEY (fast inference fallback)  
- NVIDIA_NIM_API_KEY (embeddings + reranking)

## Weekly Update Flow
Upload a new CSV → system automatically:
- Detects new vs changed vs unchanged tickets
- Only re-embeds what changed
- Runs drift checks
- Updates aggregates
- No downtime, no full re-index

## Architecture
[Include architecture diagram as ASCII art]
```

---

**START BUILDING NOW. Do not ask for clarification. Make reasonable decisions for anything not specified. Prioritize correctness and production quality over speed of delivery.**


##### Additional Note:
The full pipeline it has to build:

- Upload → Validate → Hash-diff (deduplication — only re-processes changed rows weekly)
- Chunk using 3 strategies: atomic per ticket, field-grouped, and thematic aggregates (product summaries, agent summaries, monthly rollups)
- Embed via NVIDIA NIM (nv-embedqa-e5-v5) with OpenAI fallback, and drift detection between runs
- Index to Qdrant with rich payload metadata for filtered retrieval
- DriftGuard — checks embedding drift, schema drift, and distribution shift on every upload
- LangGraph RAG graph — classify query intent → hybrid retrieval (vector + BM25 + reranking) → route to text synthesis or chart spec generation
- Query Router — categorizes every question into TEXT_ANSWER, CHART_BAR/LINE/PIE/SCATTER, CHART_TABLE, or HYBRID
- Chart Generator — LLM produces structured JSON chart specs derived from retrieved context, rendered by Recharts on the frontend
- Redis conversation memory per session, 10-turn sliding window
Celery + SSE streaming for real-time pipeline progress