import logging
import time
from typing import Any, Dict, List, Optional, TypedDict

from langgraph.graph import END, StateGraph

from app.config import settings
from app.models.schemas import (
    ChartSpec, Citation, IntentType, QueryIntent, RetrievedChunk,
    ResponseType, TableData,
)

logger = logging.getLogger(__name__)


class RAGState(TypedDict, total=False):
    query: str
    session_id: str
    conversation_history: List[dict]
    filters: Optional[Dict[str, Any]]
    intent: Optional[QueryIntent]
    retrieved_chunks: List[RetrievedChunk]
    sql_results: Optional[Dict[str, Any]]
    answer_text: Optional[str]
    chart_specs: List[ChartSpec]
    table_data: Optional[TableData]
    citations: List[Citation]
    response_type: Optional[ResponseType]
    model_used: str
    retrieval_time_ms: float
    total_time_ms: float
    error: Optional[str]


class RAGGraph:
    """LangGraph agentic RAG query pipeline."""

    def __init__(self, qdrant_client, redis_client, db_session):
        self.qdrant = qdrant_client
        self.redis = redis_client
        self.db = db_session
        self.graph = self._build_graph()

    def _build_graph(self) -> Any:
        workflow = StateGraph(RAGState)

        workflow.add_node("classify_intent", self.classify_intent)
        workflow.add_node("retrieve_context", self.retrieve_context)
        workflow.add_node("sql_query", self.sql_query)
        workflow.add_node("synthesize_answer", self.synthesize_answer)
        workflow.add_node("generate_chart_spec", self.generate_chart_spec)
        workflow.add_node("format_response", self.format_response)

        workflow.set_entry_point("classify_intent")

        workflow.add_conditional_edges(
            "classify_intent",
            self._route_by_intent,
            {
                "retrieve_text": "retrieve_context",
                "retrieve_chart": "retrieve_context",
                "retrieve_hybrid": "retrieve_context",
                "table_query": "sql_query",
            },
        )

        workflow.add_conditional_edges(
            "retrieve_context",
            self._route_after_retrieval,
            {
                "synthesize": "synthesize_answer",
                "chart": "generate_chart_spec",
                "hybrid_synth": "synthesize_answer",
            },
        )

        workflow.add_edge("sql_query", "format_response")
        workflow.add_conditional_edges(
            "synthesize_answer",
            self._after_synthesis,
            {"generate_chart_spec": "generate_chart_spec", "format_response": "format_response"},
        )
        workflow.add_edge("generate_chart_spec", "format_response")
        workflow.add_edge("format_response", END)

        return workflow.compile()

    async def run(self, query: str, session_id: str, conversation_history: List[dict],
                  filters: Optional[Dict[str, Any]] = None) -> RAGState:
        """Execute the RAG pipeline."""
        start = time.time()

        initial_state: RAGState = {
            "query": query,
            "session_id": session_id,
            "conversation_history": conversation_history,
            "filters": filters,
            "intent": None,
            "retrieved_chunks": [],
            "sql_results": None,
            "answer_text": None,
            "chart_specs": [],
            "table_data": None,
            "citations": [],
            "response_type": None,
            "model_used": settings.OPENAI_MODEL,
            "retrieval_time_ms": 0,
            "total_time_ms": 0,
            "error": None,
        }

        result = await self.graph.ainvoke(initial_state)
        result["total_time_ms"] = round((time.time() - start) * 1000, 2)
        return result

    # --- Nodes ---

    async def classify_intent(self, state: RAGState) -> RAGState:
        """Classify query intent."""
        from app.rag.router import QueryRouter

        router = QueryRouter()
        intent = await router.classify(
            state["query"], state.get("conversation_history", [])
        )

        # Override filters from API request
        if state.get("filters"):
            api_filters = state["filters"]
            for key, val in api_filters.items():
                if val is not None and hasattr(intent.filters, key):
                    setattr(intent.filters, key, val)

        state["intent"] = intent
        logger.info(f"Intent classified: {intent.intent.value}")
        return state

    async def retrieve_context(self, state: RAGState) -> RAGState:
        """Retrieve relevant chunks."""
        from app.rag.retriever import HybridRetriever

        start = time.time()
        retriever = HybridRetriever(self.qdrant)
        chunks = await retriever.retrieve(state["query"], state["intent"])
        state["retrieved_chunks"] = chunks
        state["retrieval_time_ms"] = round((time.time() - start) * 1000, 2)
        logger.info(f"Retrieved {len(chunks)} chunks in {state['retrieval_time_ms']}ms")
        return state

    async def sql_query(self, state: RAGState) -> RAGState:
        """Direct SQL query for table results."""
        from sqlalchemy import select, func, text
        from app.models.database import Ticket

        intent = state["intent"]
        filters = intent.filters if intent else None

        try:
            stmt = select(
                Ticket.id, Ticket.subject, Ticket.product, Ticket.assignee,
                Ticket.status, Ticket.priority, Ticket.created_at,
                Ticket.full_resolution_minutes, Ticket.satisfaction,
            )

            if filters:
                if filters.product:
                    stmt = stmt.where(Ticket.product == filters.product)
                if filters.assignee:
                    stmt = stmt.where(Ticket.assignee == filters.assignee)
                if filters.shift:
                    stmt = stmt.where(Ticket.shift == filters.shift)
                if filters.issue_type:
                    stmt = stmt.where(Ticket.issue_type == filters.issue_type)
                if filters.priority:
                    stmt = stmt.where(Ticket.priority == filters.priority)

            stmt = stmt.order_by(Ticket.created_at.desc()).limit(50)
            result = await self.db.execute(stmt)
            rows = result.fetchall()

            columns = ["id", "subject", "product", "assignee", "status",
                       "priority", "created_at", "resolution_minutes", "satisfaction"]

            table_rows = []
            for row in rows:
                table_rows.append({
                    "id": row.id,
                    "subject": row.subject or "",
                    "product": row.product or "",
                    "assignee": row.assignee or "",
                    "status": row.status or "",
                    "priority": row.priority or "",
                    "created_at": row.created_at.isoformat() if row.created_at else "",
                    "resolution_minutes": row.full_resolution_minutes,
                    "satisfaction": row.satisfaction or "",
                })

            state["table_data"] = TableData(columns=columns, rows=table_rows)
            state["response_type"] = ResponseType.TABLE
            logger.info(f"SQL query returned {len(table_rows)} rows")

        except Exception as e:
            logger.error(f"SQL query failed: {e}")
            state["error"] = str(e)

        return state

    async def synthesize_answer(self, state: RAGState) -> RAGState:
        """Generate text answer from context."""
        from app.rag.synthesizer import Synthesizer

        synth = Synthesizer()
        try:
            answer, citations = await synth.synthesize(
                state["query"],
                state["retrieved_chunks"],
                state.get("conversation_history"),
            )
            state["answer_text"] = answer
            state["citations"] = citations
            state["model_used"] = settings.OPENAI_MODEL
        except Exception as e:
            logger.warning(f"Primary synthesis failed: {e}")
            if settings.ENABLE_GROQ_FALLBACK:
                answer, citations = await synth.synthesize_with_groq(
                    state["query"],
                    state["retrieved_chunks"],
                    state.get("conversation_history"),
                )
                state["answer_text"] = answer
                state["citations"] = citations
                state["model_used"] = settings.GROQ_MODEL

        return state

    async def generate_chart_spec(self, state: RAGState) -> RAGState:
        """Generate chart specification from context."""
        from app.rag.chart_generator import ChartGenerator

        generator = ChartGenerator()
        spec = await generator.generate(
            state["query"], state["intent"], state["retrieved_chunks"]
        )

        if spec:
            state["chart_specs"] = [spec]
        return state

    async def format_response(self, state: RAGState) -> RAGState:
        """Determine final response type."""
        intent = state.get("intent")

        if state.get("response_type"):
            # Already set (e.g., by sql_query)
            return state

        has_text = bool(state.get("answer_text"))
        has_charts = bool(state.get("chart_specs"))

        if has_text and has_charts:
            state["response_type"] = ResponseType.HYBRID
        elif has_charts:
            state["response_type"] = ResponseType.CHART
        elif state.get("table_data"):
            state["response_type"] = ResponseType.TABLE
        else:
            state["response_type"] = ResponseType.TEXT

        return state

    # --- Routing ---

    def _route_by_intent(self, state: RAGState) -> str:
        intent = state.get("intent")
        if not intent:
            return "retrieve_text"

        if intent.intent == IntentType.CHART_TABLE:
            return "table_query"
        elif intent.intent == IntentType.HYBRID:
            return "retrieve_hybrid"
        elif intent.intent in (
            IntentType.CHART_BAR, IntentType.CHART_PIE,
            IntentType.CHART_LINE, IntentType.CHART_SCATTER,
        ):
            return "retrieve_chart"
        return "retrieve_text"

    def _route_after_retrieval(self, state: RAGState) -> str:
        intent = state.get("intent")
        if not intent:
            return "synthesize"

        if intent.intent == IntentType.HYBRID:
            return "hybrid_synth"
        elif intent.intent in (
            IntentType.CHART_BAR, IntentType.CHART_PIE,
            IntentType.CHART_LINE, IntentType.CHART_SCATTER,
        ):
            return "chart"
        return "synthesize"

    @staticmethod
    def _after_synthesis(state: RAGState) -> str:
        intent = state.get("intent")
        if intent and intent.intent == IntentType.HYBRID:
            return "generate_chart_spec"
        return "format_response"
