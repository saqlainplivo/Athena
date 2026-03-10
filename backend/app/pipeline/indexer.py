import logging
import asyncio
import uuid
from typing import List

from qdrant_client import AsyncQdrantClient, models

from app.config import settings
from app.models.schemas import Chunk

logger = logging.getLogger(__name__)


def _deterministic_uuid(ticket_id, chunk_index: int) -> str:
    """Generate deterministic UUID from ticket_id + chunk_index for idempotent upserts."""
    name = f"{ticket_id}_{chunk_index}"
    return str(uuid.uuid5(uuid.NAMESPACE_DNS, name))


class QdrantIndexer:
    """Manages Qdrant collection with full metadata payload storage."""

    def __init__(self, client: AsyncQdrantClient):
        self.client = client
        self.collection = settings.QDRANT_COLLECTION
        self.dim = settings.EMBEDDING_DIM

    async def ensure_collection(self):
        """Create collection if not exists with proper config and payload indexes."""
        collections = await self.client.get_collections()
        existing = [c.name for c in collections.collections]

        if self.collection not in existing:
            logger.info(f"Creating Qdrant collection: {self.collection}")
            await self.client.create_collection(
                collection_name=self.collection,
                vectors_config=models.VectorParams(
                    size=self.dim,
                    distance=models.Distance.COSINE,
                ),
                optimizers_config=models.OptimizersConfigDiff(
                    indexing_threshold=20000,
                ),
            )

            # Create payload indexes for filtered retrieval
            payload_indexes = [
                ("product", models.PayloadSchemaType.KEYWORD),
                ("issue_type", models.PayloadSchemaType.KEYWORD),
                ("assignee", models.PayloadSchemaType.KEYWORD),
                ("shift", models.PayloadSchemaType.KEYWORD),
                ("created_month", models.PayloadSchemaType.KEYWORD),
                ("satisfaction", models.PayloadSchemaType.KEYWORD),
                ("priority", models.PayloadSchemaType.KEYWORD),
                ("segment", models.PayloadSchemaType.KEYWORD),
                ("status", models.PayloadSchemaType.KEYWORD),
                ("country", models.PayloadSchemaType.KEYWORD),
                ("support_tier", models.PayloadSchemaType.KEYWORD),
                ("chunk_type", models.PayloadSchemaType.KEYWORD),
                ("chunk_aspect", models.PayloadSchemaType.KEYWORD),
            ]

            for field_name, schema_type in payload_indexes:
                await self.client.create_payload_index(
                    collection_name=self.collection,
                    field_name=field_name,
                    field_schema=schema_type,
                )

            logger.info(f"Collection {self.collection} created with payload indexes")
        else:
            logger.info(f"Collection {self.collection} already exists")

    async def upsert_chunks(
        self, chunks: List[Chunk], embeddings: List[List[float]]
    ):
        """Upsert chunks with deterministic point IDs for idempotency."""
        if not chunks or not embeddings:
            return

        points = []
        for chunk, embedding in zip(chunks, embeddings):
            point_id = _deterministic_uuid(
                chunk.ticket_id or chunk.chunk_id, chunk.chunk_index
            )

            payload = {
                "chunk_id": chunk.chunk_id,
                "ticket_id": chunk.ticket_id,
                "chunk_index": chunk.chunk_index,
                "text": chunk.text,
                "chunk_type": chunk.chunk_type,
                **chunk.metadata,
            }

            points.append(
                models.PointStruct(
                    id=point_id,
                    vector=embedding,
                    payload=payload,
                )
            )

        # Upsert in batches of 100
        batch_size = 100
        for i in range(0, len(points), batch_size):
            batch = points[i : i + batch_size]
            for attempt in range(3):
                try:
                    await self.client.upsert(
                        collection_name=self.collection,
                        points=batch,
                    )
                    break
                except Exception as e:
                    if attempt == 2:
                        raise
                    wait_s = 2 ** attempt
                    logger.warning(
                        f"Qdrant upsert failed for batch {i//batch_size + 1}, "
                        f"retrying in {wait_s}s: {e}"
                    )
                    await asyncio.sleep(wait_s)

        logger.info(f"Upserted {len(points)} points to Qdrant")

    async def delete_stale(self, ticket_ids: List[int]):
        """Delete all chunks for given ticket IDs (used when ticket is updated)."""
        if not ticket_ids:
            return

        await self.client.delete(
            collection_name=self.collection,
            points_selector=models.FilterSelector(
                filter=models.Filter(
                    must=[
                        models.FieldCondition(
                            key="ticket_id",
                            match=models.MatchAny(any=ticket_ids),
                        )
                    ]
                )
            ),
        )
        logger.info(f"Deleted chunks for {len(ticket_ids)} tickets from Qdrant")

    async def get_collection_info(self) -> dict:
        """Get collection stats."""
        try:
            info = await self.client.get_collection(self.collection)
            return {
                "vectors_count": info.vectors_count,
                "points_count": info.points_count,
                "status": info.status.value,
            }
        except Exception:
            return {"vectors_count": 0, "points_count": 0, "status": "not_found"}
