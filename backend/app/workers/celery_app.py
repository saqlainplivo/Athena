import asyncio
import json
import logging
import traceback
from datetime import datetime

from celery import Celery
from sqlalchemy import create_engine, update
from sqlalchemy.orm import Session, sessionmaker

from app.config import settings

logger = logging.getLogger(__name__)

celery_app = Celery(
    "plivo_intelligence",
    broker=settings.REDIS_URL,
    backend=settings.REDIS_URL,
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    task_acks_late=True,
    worker_prefetch_multiplier=1,
)

# Sync engine for Celery worker (runs in sync context)
sync_engine = create_engine(settings.POSTGRES_URL_SYNC, pool_size=5, max_overflow=10)
SyncSession = sessionmaker(bind=sync_engine)


def _update_pipeline_status(run_id: str, status: str, progress_pct: int = 0,
                            stats=None, error=None):
    """Update pipeline_run record in PostgreSQL."""
    from app.models.database import PipelineRun
    session = SyncSession()
    try:
        stmt = (
            update(PipelineRun)
            .where(PipelineRun.run_id == run_id)
            .values(
                status=status,
                progress_pct=progress_pct,
                stats=stats,
                error=error,
                completed_at=datetime.utcnow() if status in ("COMPLETE", "FAILED") else None,
            )
        )
        session.execute(stmt)
        session.commit()
    finally:
        session.close()


@celery_app.task(bind=True, max_retries=3, default_retry_delay=30)
def run_ingestion_pipeline(self, run_id: str, file_path: str):
    """Run the full ingestion pipeline as a Celery task."""
    logger.info(f"[{run_id}] Starting ingestion pipeline for {file_path}")
    _update_pipeline_status(run_id, "RUNNING", 5)

    try:
        # Run the async pipeline in a new event loop
        result = asyncio.get_event_loop().run_until_complete(
            _run_async_pipeline(run_id, file_path)
        )

        stats = result.get("ingestion_result")
        stats_dict = None
        if stats:
            stats_dict = {
                "new": stats.new,
                "updated": stats.updated,
                "skipped": stats.skipped,
                "total": stats.total,
                "chunks_created": stats.chunks_created,
                "embed_time_s": result.get("stats", {}).get("embed_time_s", 0),
            }

        _update_pipeline_status(run_id, "COMPLETE", 100, stats=stats_dict)
        logger.info(f"[{run_id}] Pipeline complete: {stats_dict}")
        return {"run_id": run_id, "status": "COMPLETE", "stats": stats_dict}

    except Exception as exc:
        error_msg = str(exc) or repr(exc)
        error_trace = traceback.format_exc()
        logger.error(f"[{run_id}] Pipeline failed: {error_msg}")
        logger.error(f"[{run_id}] Traceback:\n{error_trace}")
        _update_pipeline_status(run_id, "FAILED", error=error_msg)

        # Retry with exponential backoff
        if self.request.retries < self.max_retries:
            raise self.retry(exc=exc)
        return {"run_id": run_id, "status": "FAILED", "error": error_msg}


async def _run_async_pipeline(run_id: str, file_path: str):
    """Execute the LangGraph ingestion pipeline."""
    import redis.asyncio as aioredis
    from qdrant_client import AsyncQdrantClient
    from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

    from app.pipeline.orchestrator import IngestionOrchestrator

    # Create async resources
    engine = create_async_engine(settings.POSTGRES_URL, pool_size=5)
    async_session = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    redis_client = aioredis.from_url(settings.REDIS_URL, decode_responses=True)
    qdrant_client = AsyncQdrantClient(url=settings.QDRANT_URL)

    try:
        async with async_session() as db:
            orchestrator = IngestionOrchestrator(
                db_session=db,
                redis_client=redis_client,
                qdrant_client=qdrant_client,
            )
            result = await orchestrator.run(run_id, file_path)
            return result
    finally:
        await qdrant_client.close()
        await redis_client.close()
        await engine.dispose()
