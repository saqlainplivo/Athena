import json
import logging
import time
from datetime import datetime
from typing import Any, Dict, List, Optional, TypedDict

from langgraph.graph import END, StateGraph

from app.config import settings
from app.models.schemas import DriftAction, DriftReport, IngestionResult

logger = logging.getLogger(__name__)


class PipelineState(TypedDict, total=False):
    run_id: str
    file_path: str
    raw_df: Any  # pd.DataFrame
    normalized_tickets: List[dict]
    new_tickets: List[dict]
    updated_tickets: List[dict]
    chunks: List[Any]
    drift_report: Optional[DriftReport]
    ingestion_result: Optional[IngestionResult]
    stats: Dict[str, Any]
    errors: List[str]
    progress_pct: int
    status: str


class IngestionOrchestrator:
    """LangGraph-based ingestion pipeline orchestrator."""

    def __init__(self, db_session, redis_client, qdrant_client):
        self.db = db_session
        self.redis = redis_client
        self.qdrant = qdrant_client
        self.graph = self._build_graph()

    def _build_graph(self) -> StateGraph:
        workflow = StateGraph(PipelineState)

        workflow.add_node("validate_csv", self.validate_csv)
        workflow.add_node("detect_changes", self.detect_changes)
        workflow.add_node("chunk_documents", self.chunk_documents)
        workflow.add_node("drift_check", self.drift_check)
        workflow.add_node("embed_and_index", self.embed_and_index)
        workflow.add_node("update_postgres", self.update_postgres)
        workflow.add_node("rebuild_aggregates", self.rebuild_aggregates)
        workflow.add_node("update_cache", self.update_cache)
        workflow.add_node("notify_complete", self.notify_complete)

        workflow.set_entry_point("validate_csv")

        workflow.add_conditional_edges(
            "validate_csv",
            self._route_after_validation,
            {"continue": "detect_changes", "abort": END},
        )
        workflow.add_edge("detect_changes", "chunk_documents")
        workflow.add_edge("chunk_documents", "drift_check")
        workflow.add_conditional_edges(
            "drift_check",
            self._route_after_drift,
            {"continue": "embed_and_index", "re_embed": "embed_and_index", "abort": END},
        )
        workflow.add_edge("embed_and_index", "update_postgres")
        workflow.add_edge("update_postgres", "rebuild_aggregates")
        workflow.add_edge("rebuild_aggregates", "update_cache")
        workflow.add_edge("update_cache", "notify_complete")
        workflow.add_edge("notify_complete", END)

        return workflow.compile()

    async def run(self, run_id: str, file_path: str) -> PipelineState:
        """Execute the full pipeline."""
        initial_state: PipelineState = {
            "run_id": run_id,
            "file_path": file_path,
            "raw_df": None,
            "normalized_tickets": [],
            "new_tickets": [],
            "updated_tickets": [],
            "chunks": [],
            "drift_report": None,
            "ingestion_result": None,
            "stats": {},
            "errors": [],
            "progress_pct": 0,
            "status": "RUNNING",
        }

        result = await self.graph.ainvoke(initial_state)
        return result

    async def _publish_progress(self, run_id: str, pct: int, node: str, message: str):
        # Update PostgreSQL so the polling endpoint can see progress
        from sqlalchemy import update
        from app.models.database import PipelineRun
        try:
            stmt = (
                update(PipelineRun)
                .where(PipelineRun.run_id == run_id)
                .values(progress_pct=pct, status="RUNNING")
            )
            await self.db.execute(stmt)
            await self.db.commit()
        except Exception as e:
            logger.warning(f"Failed to update progress in DB: {e}")

        # Also publish to Redis for SSE
        if self.redis:
            await self.redis.publish(
                f"pipeline:{run_id}",
                json.dumps({
                    "type": "progress", "node": node,
                    "pct": pct, "message": message,
                }),
            )

    async def _update_run_stats(self, run_id: str, updates: Dict[str, Any]) -> None:
        """Merge checkpoint/progress stats into pipeline_runs.stats."""
        from sqlalchemy import select, update
        from app.models.database import PipelineRun

        try:
            row = await self.db.execute(
                select(PipelineRun.stats).where(PipelineRun.run_id == run_id)
            )
            current_stats = row.scalar_one_or_none() or {}
            merged = {**current_stats, **updates}
            stmt = (
                update(PipelineRun)
                .where(PipelineRun.run_id == run_id)
                .values(stats=merged)
            )
            await self.db.execute(stmt)
            await self.db.commit()
        except Exception as e:
            logger.warning(f"[{run_id}] Failed to update run stats checkpoint: {e}")

    async def _get_embed_checkpoint(self, run_id: str, total_chunks: int) -> int:
        """Return resumable chunk index for embed/index stage."""
        from sqlalchemy import select
        from app.models.database import PipelineRun

        try:
            row = await self.db.execute(
                select(PipelineRun.stats).where(PipelineRun.run_id == run_id)
            )
            stats = row.scalar_one_or_none() or {}
            checkpoint = int(stats.get("embed_indexed_chunks", 0) or 0)
            checkpoint_total = int(stats.get("embed_total_chunks", 0) or 0)
            # Resume only when the checkpoint belongs to this exact chunk set.
            if checkpoint_total == total_chunks and 0 <= checkpoint <= total_chunks:
                return checkpoint
        except Exception as e:
            logger.warning(f"[{run_id}] Failed to load embed checkpoint: {e}")
        return 0

    # --- Graph Nodes ---

    async def validate_csv(self, state: PipelineState) -> PipelineState:
        """Validate CSV schema and data types."""
        import pandas as pd

        run_id = state["run_id"]
        file_path = state["file_path"]
        await self._publish_progress(run_id, 5, "validate_csv", "Validating CSV schema...")

        try:
            df = pd.read_csv(file_path, dtype=str, na_values=["-", "", "n/a", "N/A"])
            state["raw_df"] = df
            state["stats"]["total_rows"] = len(df)

            # Check for essential columns
            required = {"Id", "Subject", "Created at"}
            actual = set(df.columns)
            missing = required - actual
            if missing:
                state["errors"].append(f"Missing required columns: {missing}")
                state["status"] = "FAILED"
                return state

            logger.info(f"[{run_id}] CSV validated: {len(df)} rows, {len(df.columns)} columns")
        except Exception as e:
            state["errors"].append(f"CSV validation failed: {str(e)}")
            state["status"] = "FAILED"
            logger.error(f"[{run_id}] CSV validation failed: {e}")

        return state

    async def detect_changes(self, state: PipelineState) -> PipelineState:
        """Hash-based deduplication against PostgreSQL."""
        from app.pipeline.ingestion import CSVIngestionPipeline

        run_id = state["run_id"]
        await self._publish_progress(run_id, 15, "detect_changes", "Detecting changes...")

        pipeline = CSVIngestionPipeline(self.db, self.redis)
        result, changed_df, new_tickets, updated_tickets = await pipeline.ingest(
            state["file_path"], run_id
        )

        state["ingestion_result"] = result
        state["new_tickets"] = new_tickets
        state["updated_tickets"] = updated_tickets
        state["normalized_tickets"] = new_tickets + updated_tickets

        await self._publish_progress(
            run_id, 25, "detect_changes",
            f"Found {result.new} new, {result.updated} updated tickets",
        )
        return state

    async def chunk_documents(self, state: PipelineState) -> PipelineState:
        """Run all chunking strategies."""
        from app.pipeline.chunker import TicketChunker

        run_id = state["run_id"]
        tickets = state["normalized_tickets"]

        if not tickets:
            await self._publish_progress(run_id, 40, "chunk_documents", "No tickets to chunk")
            return state

        await self._publish_progress(
            run_id, 30, "chunk_documents", f"Chunking {len(tickets)} tickets..."
        )

        chunker = TicketChunker()
        chunks = chunker.chunk_tickets(tickets)
        state["chunks"] = chunks

        await self._publish_progress(
            run_id, 40, "chunk_documents", f"Created {len(chunks)} chunks"
        )
        logger.info(f"[{run_id}] Created {len(chunks)} chunks from {len(tickets)} tickets")
        return state

    async def drift_check(self, state: PipelineState) -> PipelineState:
        """Run DriftGuard checks."""
        from app.pipeline.drift_guard import DriftGuard
        from app.pipeline.embedder import EmbeddingService
        from app.pipeline.indexer import QdrantIndexer

        run_id = state["run_id"]
        await self._publish_progress(run_id, 45, "drift_check", "Running drift checks...")

        embedder = EmbeddingService()
        guard = DriftGuard(embedder)

        # Get current collection size
        indexer = QdrantIndexer(self.qdrant)
        collection_info = await indexer.get_collection_info()
        prev_size = collection_info.get("points_count", 0)

        df = state.get("raw_df")
        if df is not None:
            report = await guard.run_checks(df, run_id, prev_size)
            state["drift_report"] = report
            logger.info(f"[{run_id}] Drift check result: {report.action.value}")
        else:
            state["drift_report"] = DriftReport(action=DriftAction.OK)

        return state

    async def embed_and_index(self, state: PipelineState) -> PipelineState:
        """Embed and upsert in streaming batches to keep memory bounded."""
        from app.pipeline.embedder import EmbeddingService
        from app.pipeline.indexer import QdrantIndexer

        run_id = state["run_id"]
        chunks = state.get("chunks", [])
        total = len(chunks)

        if not chunks:
            await self._publish_progress(run_id, 80, "embed_and_index", "No chunks to index")
            return state

        await self._publish_progress(
            run_id, 50, "embed_and_index", f"Embedding and indexing {total} chunks..."
        )

        embedder = EmbeddingService()
        indexer = QdrantIndexer(self.qdrant)
        await indexer.ensure_collection()

        # Delete stale chunks for updated tickets before re-indexing.
        updated_ids = [t["id"] for t in state.get("updated_tickets", [])]
        if updated_ids:
            await indexer.delete_stale(updated_ids)

        # Process in bounded batches to avoid holding all embeddings in memory.
        stream_batch_size = min(512, max(1, settings.EMBEDDING_BATCH_SIZE))
        checkpoint = await self._get_embed_checkpoint(run_id, total)
        indexed = checkpoint
        start = time.time()

        if checkpoint > 0:
            await self._publish_progress(
                run_id,
                50 + int((checkpoint / total) * 30),
                "embed_and_index",
                f"Resuming indexing from checkpoint {checkpoint}/{total}",
            )

        for i in range(checkpoint, total, stream_batch_size):
            chunk_batch = chunks[i : i + stream_batch_size]
            texts = [c.text for c in chunk_batch]
            embeddings = await embedder.embed_batch(texts)
            await indexer.upsert_chunks(chunk_batch, embeddings)

            indexed += len(chunk_batch)
            pct = 50 + int((indexed / total) * 30)  # 50 -> 80
            elapsed = time.time() - start
            rate = indexed / elapsed if elapsed > 0 else 0
            eta = (total - indexed) / rate if rate > 0 else 0

            await self._publish_progress(
                run_id,
                pct,
                "embed_and_index",
                f"Indexed {indexed}/{total} chunks ({pct}%) | {rate:.0f} chunks/s | ETA {eta:.0f}s",
            )
            await self._update_run_stats(
                run_id,
                {
                    "embed_indexed_chunks": indexed,
                    "embed_total_chunks": total,
                    "embedding_model": embedder.active_model,
                    "embed_stage": "running",
                },
            )

        elapsed = time.time() - start
        state["stats"]["embed_time_s"] = round(elapsed, 2)
        state["stats"]["embedding_model"] = embedder.active_model

        if state.get("ingestion_result"):
            state["ingestion_result"].chunks_created = total

        await self._publish_progress(
            run_id, 80, "embed_and_index", f"Indexed {total} chunks in {elapsed:.1f}s"
        )
        await self._update_run_stats(
            run_id,
            {
                "embed_indexed_chunks": total,
                "embed_total_chunks": total,
                "embedding_model": embedder.active_model,
                "embed_stage": "complete",
            },
        )
        return state

    async def update_postgres(self, state: PipelineState) -> PipelineState:
        """Upsert ticket records and hashes."""
        from app.pipeline.ingestion import CSVIngestionPipeline

        run_id = state["run_id"]
        await self._publish_progress(run_id, 85, "update_postgres", "Updating database...")

        pipeline = CSVIngestionPipeline(self.db)
        embedding_model = state.get("stats", {}).get("embedding_model", "nvidia")

        await pipeline.upsert_tickets_to_postgres(
            state.get("new_tickets", []),
            state.get("updated_tickets", []),
            embedding_model,
        )
        return state

    async def rebuild_aggregates(self, state: PipelineState) -> PipelineState:
        """Rebuild aggregate summary chunks with updated data."""
        run_id = state["run_id"]
        await self._publish_progress(
            run_id, 90, "rebuild_aggregates", "Rebuilding aggregate summaries..."
        )
        # Aggregate chunks are already included in chunk_documents step
        # In a full implementation, we'd query all tickets from Postgres
        # and rebuild aggregates across the entire dataset
        return state

    async def update_cache(self, state: PipelineState) -> PipelineState:
        """Invalidate Redis cache for affected metrics."""
        run_id = state["run_id"]
        await self._publish_progress(run_id, 95, "update_cache", "Invalidating caches...")

        if self.redis:
            # Invalidate all analytics cache keys
            keys = []
            async for key in self.redis.scan_iter("analytics:*"):
                keys.append(key)
            async for key in self.redis.scan_iter("chat_cache:*"):
                keys.append(key)
            if keys:
                await self.redis.delete(*keys)
                logger.info(f"[{run_id}] Invalidated {len(keys)} cache keys")

        return state

    async def notify_complete(self, state: PipelineState) -> PipelineState:
        """Publish pipeline completion event."""
        run_id = state["run_id"]
        state["status"] = "COMPLETE"
        state["progress_pct"] = 100

        await self._publish_progress(run_id, 100, "complete", "Pipeline complete!")

        if self.redis:
            await self.redis.publish(
                f"pipeline:{run_id}",
                json.dumps({"type": "complete", "pct": 100, "stats": state.get("stats", {})}),
            )

        result = state.get("ingestion_result")
        if result:
            logger.info(
                f"[{run_id}] Pipeline complete: new={result.new}, "
                f"updated={result.updated}, skipped={result.skipped}, "
                f"chunks={result.chunks_created}"
            )
        return state

    # --- Routing Functions ---

    def _route_after_validation(self, state: PipelineState) -> str:
        if state.get("status") == "FAILED" or state.get("errors"):
            return "abort"
        return "continue"

    def _route_after_drift(self, state: PipelineState) -> str:
        report = state.get("drift_report")
        if report and report.action == DriftAction.BLOCK:
            return "abort"
        if report and report.action == DriftAction.RE_EMBED:
            return "re_embed"
        return "continue"
