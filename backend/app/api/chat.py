import logging
import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.dependencies import get_db, get_qdrant, get_redis
from app.models.schemas import (
    ChatRequest, ChatResponse, ResponseMetadata, ResponseType,
)
from app.rag.graph import RAGGraph
from app.rag.memory import ConversationMemory

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api", tags=["chat"])


@router.post("/chat", response_model=ChatResponse)
async def chat(
    request: ChatRequest,
    db: AsyncSession = Depends(get_db),
):
    """Main RAG query endpoint."""
    session_id = request.session_id or str(uuid.uuid4())[:12]

    redis = get_redis()
    qdrant = await get_qdrant()

    # Load conversation history
    memory = ConversationMemory(redis)
    history = await memory.get_history(session_id)

    # Prepare filters dict
    filters_dict = None
    if request.filters:
        filters_dict = {
            k: v for k, v in request.filters.model_dump().items()
            if v is not None
        }

    # Run RAG graph
    rag = RAGGraph(qdrant_client=qdrant, redis_client=redis, db_session=db)
    result = await rag.run(
        query=request.query,
        session_id=session_id,
        conversation_history=history,
        filters=filters_dict,
    )

    # Store turn in memory
    assistant_msg = result.get("answer_text", "")
    metadata = {
        "intent": result["intent"].intent.value if result.get("intent") else "unknown",
        "has_chart": bool(result.get("chart_specs")),
    }
    await memory.add_turn(session_id, request.query, assistant_msg, metadata)

    # Build response
    intent_str = result["intent"].intent.value if result.get("intent") else "TEXT_ANSWER"
    response_type = result.get("response_type", ResponseType.TEXT)

    return ChatResponse(
        session_id=session_id,
        query=request.query,
        intent=intent_str,
        response_type=response_type,
        text_answer=result.get("answer_text"),
        chart_specs=result.get("chart_specs") or None,
        table_data=result.get("table_data"),
        citations=result.get("citations", []),
        metadata=ResponseMetadata(
            model_used=result.get("model_used", ""),
            retrieval_time_ms=result.get("retrieval_time_ms", 0),
            total_time_ms=result.get("total_time_ms", 0),
            chunks_retrieved=len(result.get("retrieved_chunks", [])),
        ),
    )


@router.delete("/chat/{session_id}")
async def clear_chat(session_id: str):
    """Clear conversation history for a session."""
    redis = get_redis()
    memory = ConversationMemory(redis)
    await memory.clear(session_id)
    return {"message": f"Session {session_id} cleared"}
