import logging
from typing import List

import httpx

from app.config import settings
from app.models.schemas import RetrievedChunk

logger = logging.getLogger(__name__)


class NVIDIAReranker:
    """NVIDIA NIM reranker for re-scoring retrieved chunks."""

    def __init__(self):
        self.model = settings.NVIDIA_RERANKER_MODEL
        self.api_key = settings.NVIDIA_NIM_API_KEY
        self.base_url = "https://integrate.api.nvidia.com/v1/ranking"

    async def rerank(
        self, query: str, chunks: List[RetrievedChunk], top_k: int = 6
    ) -> List[RetrievedChunk]:
        """Rerank chunks using NVIDIA NIM reranker API."""
        if not chunks:
            return []

        passages = [{"text": c.text[:2000]} for c in chunks]

        payload = {
            "model": self.model,
            "query": {"text": query},
            "passages": passages,
        }

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                response = await client.post(
                    self.base_url,
                    json=payload,
                    headers=headers,
                )
                response.raise_for_status()
                data = response.json()

            rankings = data.get("rankings", [])
            rankings.sort(key=lambda x: x.get("logit", 0), reverse=True)

            reranked = []
            for rank_item in rankings[:top_k]:
                idx = rank_item.get("index", 0)
                if idx < len(chunks):
                    chunk = chunks[idx]
                    chunk.score = float(rank_item.get("logit", 0))
                    chunk.source = "reranked"
                    reranked.append(chunk)

            logger.info(f"Reranked {len(chunks)} → {len(reranked)} chunks")
            return reranked

        except Exception as e:
            logger.warning(f"NVIDIA reranker failed: {e}")
            return chunks[:top_k]
