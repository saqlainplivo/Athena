import logging
from collections import defaultdict
from typing import Any, Dict, List, Optional

from qdrant_client import AsyncQdrantClient, models
from rank_bm25 import BM25Okapi

from app.config import settings
from app.models.schemas import IntentType, QueryFilters, QueryIntent, RetrievedChunk
from app.pipeline.embedder import EmbeddingService
from app.rag.reranker import NVIDIAReranker

logger = logging.getLogger(__name__)


class HybridRetriever:
    """Hybrid retrieval: dense vector search + sparse BM25 + metadata filtering + reranking."""

    def __init__(self, qdrant_client: AsyncQdrantClient):
        self.qdrant = qdrant_client
        self.collection = settings.QDRANT_COLLECTION
        self.embedder = EmbeddingService()
        self.reranker = NVIDIAReranker()
        self.top_k = settings.SIMILARITY_TOP_K
        self.rerank_top_k = settings.RERANKER_TOP_K

    async def retrieve(
        self, query: str, intent: QueryIntent
    ) -> List[RetrievedChunk]:
        """Full hybrid retrieval pipeline."""
        logger.info(f"Retrieving for query: {query[:80]}...")

        # 1. Build Qdrant filter
        qdrant_filter = self.build_qdrant_filter(intent.filters)

        # 2. Prefer aggregate chunks for trend/distribution queries
        prefer_aggregates = intent.intent in (
            IntentType.CHART_PIE, IntentType.CHART_LINE,
            IntentType.CHART_BAR, IntentType.HYBRID,
        )

        # 3. Dense vector retrieval
        query_embedding = await self.embedder.embed_query(query)
        dense_results = await self._dense_search(query_embedding, qdrant_filter, prefer_aggregates)

        # 4. BM25 sparse retrieval
        sparse_results = await self._sparse_search(query, qdrant_filter)

        # 5. Reciprocal Rank Fusion
        fused = self.reciprocal_rank_fusion(dense_results, sparse_results)

        # 6. Rerank with NVIDIA NIM
        if settings.ENABLE_NVIDIA_RERANKER and fused:
            try:
                reranked = await self.reranker.rerank(
                    query, fused, top_k=self.rerank_top_k
                )
                logger.info(f"Reranked {len(fused)} → {len(reranked)} chunks")
                return reranked
            except Exception as e:
                logger.warning(f"Reranking failed, using fusion results: {e}")

        return fused[: self.rerank_top_k]

    async def _dense_search(
        self,
        query_embedding: List[float],
        qdrant_filter: Optional[models.Filter],
        prefer_aggregates: bool,
    ) -> List[RetrievedChunk]:
        """Vector similarity search with optional aggregate preference."""
        results = []

        # If preferring aggregates, search aggregate chunks first
        if prefer_aggregates:
            agg_filter_conditions = []
            if qdrant_filter and qdrant_filter.must:
                agg_filter_conditions.extend(qdrant_filter.must)
            agg_filter_conditions.append(
                models.FieldCondition(
                    key="chunk_type",
                    match=models.MatchValue(value="aggregate"),
                )
            )

            try:
                agg_results = await self.qdrant.search(
                    collection_name=self.collection,
                    query_vector=query_embedding,
                    query_filter=models.Filter(must=agg_filter_conditions),
                    limit=5,
                )
                for hit in agg_results:
                    results.append(RetrievedChunk(
                        chunk_id=hit.payload.get("chunk_id", ""),
                        text=hit.payload.get("text", ""),
                        score=hit.score,
                        metadata=hit.payload,
                        source="vector_aggregate",
                    ))
            except Exception as e:
                logger.debug(f"Aggregate search failed: {e}")

        # Main dense search
        try:
            hits = await self.qdrant.search(
                collection_name=self.collection,
                query_vector=query_embedding,
                query_filter=qdrant_filter,
                limit=self.top_k,
            )
            for hit in hits:
                results.append(RetrievedChunk(
                    chunk_id=hit.payload.get("chunk_id", ""),
                    text=hit.payload.get("text", ""),
                    score=hit.score,
                    metadata=hit.payload,
                    source="vector",
                ))
        except Exception as e:
            logger.error(f"Dense search failed: {e}")

        return results

    async def _sparse_search(
        self, query: str, qdrant_filter: Optional[models.Filter]
    ) -> List[RetrievedChunk]:
        """BM25 keyword search over indexed chunks."""
        try:
            # Scroll chunks from Qdrant for BM25 (with filter)
            all_chunks = []
            offset = None
            scroll_limit = 500  # Limit for BM25 corpus

            scroll_result = await self.qdrant.scroll(
                collection_name=self.collection,
                scroll_filter=qdrant_filter,
                limit=scroll_limit,
                with_payload=True,
                with_vectors=False,
            )
            points, _ = scroll_result
            all_chunks.extend(points)

            if not all_chunks:
                return []

            # Build BM25 index
            corpus = [p.payload.get("text", "") for p in all_chunks]
            tokenized_corpus = [doc.lower().split() for doc in corpus]
            bm25 = BM25Okapi(tokenized_corpus)

            # Score query
            tokenized_query = query.lower().split()
            scores = bm25.get_scores(tokenized_query)

            # Get top results
            scored = list(zip(all_chunks, scores))
            scored.sort(key=lambda x: x[1], reverse=True)

            results = []
            for point, score in scored[: self.top_k]:
                if score > 0:
                    results.append(RetrievedChunk(
                        chunk_id=point.payload.get("chunk_id", ""),
                        text=point.payload.get("text", ""),
                        score=float(score),
                        metadata=point.payload,
                        source="bm25",
                    ))

            return results

        except Exception as e:
            logger.warning(f"BM25 search failed: {e}")
            return []

    def build_qdrant_filter(self, filters: QueryFilters) -> Optional[models.Filter]:
        """Build Qdrant filter from structured query filters."""
        conditions = []

        if filters.product:
            conditions.append(
                models.FieldCondition(
                    key="product",
                    match=models.MatchValue(value=filters.product),
                )
            )
        if filters.assignee:
            conditions.append(
                models.FieldCondition(
                    key="assignee",
                    match=models.MatchValue(value=filters.assignee),
                )
            )
        if filters.shift:
            conditions.append(
                models.FieldCondition(
                    key="shift",
                    match=models.MatchValue(value=filters.shift),
                )
            )
        if filters.country:
            conditions.append(
                models.FieldCondition(
                    key="country",
                    match=models.MatchValue(value=filters.country),
                )
            )
        if filters.issue_type:
            conditions.append(
                models.FieldCondition(
                    key="issue_type",
                    match=models.MatchValue(value=filters.issue_type),
                )
            )
        if filters.priority:
            conditions.append(
                models.FieldCondition(
                    key="priority",
                    match=models.MatchValue(value=filters.priority),
                )
            )
        if filters.segment:
            conditions.append(
                models.FieldCondition(
                    key="segment",
                    match=models.MatchValue(value=filters.segment),
                )
            )
        if filters.date_from:
            conditions.append(
                models.FieldCondition(
                    key="created_month",
                    match=models.MatchValue(value=filters.date_from[:7]),
                )
            )

        if not conditions:
            return None

        return models.Filter(must=conditions)

    def reciprocal_rank_fusion(
        self,
        dense_results: List[RetrievedChunk],
        sparse_results: List[RetrievedChunk],
        k: int = 60,
    ) -> List[RetrievedChunk]:
        """Merge dense and sparse results using Reciprocal Rank Fusion."""
        chunk_scores: Dict[str, float] = defaultdict(float)
        chunk_map: Dict[str, RetrievedChunk] = {}

        for rank, chunk in enumerate(dense_results):
            chunk_scores[chunk.chunk_id] += 1.0 / (k + rank + 1)
            chunk_map[chunk.chunk_id] = chunk

        for rank, chunk in enumerate(sparse_results):
            chunk_scores[chunk.chunk_id] += 1.0 / (k + rank + 1)
            if chunk.chunk_id not in chunk_map:
                chunk_map[chunk.chunk_id] = chunk

        sorted_ids = sorted(chunk_scores.keys(), key=lambda x: chunk_scores[x], reverse=True)

        fused = []
        for cid in sorted_ids:
            chunk = chunk_map[cid]
            chunk.score = chunk_scores[cid]
            chunk.source = "fused"
            fused.append(chunk)

        return fused
