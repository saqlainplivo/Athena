import logging
import time
from typing import List, Optional

import numpy as np
from openai import AsyncOpenAI

from app.config import settings

logger = logging.getLogger(__name__)


class EmbeddingService:
    """
    Dual embedding backend with automatic fallback.
    Primary: NVIDIA NIM (nvidia/nv-embedqa-e5-v5, dim=1024)
    Fallback: OpenAI text-embedding-3-large (dim=3072, truncated to 1024)

    After first NVIDIA failure, switches to OpenAI for the rest of the run
    to avoid wasting time on repeated 404s.
    """

    # Class-level flag so all instances share the fallback state within a process
    _nvidia_failed = False

    def __init__(self):
        self.nvidia_client = AsyncOpenAI(
            api_key=settings.NVIDIA_NIM_API_KEY,
            base_url="https://integrate.api.nvidia.com/v1",
        )
        self.openai_client = AsyncOpenAI(api_key=settings.OPENAI_API_KEY)
        self.batch_size = settings.EMBEDDING_BATCH_SIZE
        self.dim = settings.EMBEDDING_DIM
        self.active_model = "openai" if EmbeddingService._nvidia_failed else "nvidia"

    async def embed_batch(
        self, texts: List[str], model: str = "nvidia"
    ) -> List[List[float]]:
        """Batch embed with retry logic and sticky fallback."""
        if not texts:
            return []

        all_embeddings: List[List[float]] = []
        start = time.time()
        total = len(texts)

        for i in range(0, total, self.batch_size):
            batch = texts[i : i + self.batch_size]
            batch = [t[:8000] for t in batch]

            if not EmbeddingService._nvidia_failed:
                try:
                    embeddings = await self._embed_nvidia(batch)
                    all_embeddings.extend(embeddings)
                    self.active_model = "nvidia"
                except Exception as e:
                    logger.warning(f"NVIDIA embedding failed, switching to OpenAI for entire run: {e}")
                    EmbeddingService._nvidia_failed = True
                    self.active_model = "openai"
                    embeddings = await self._embed_openai(batch)
                    all_embeddings.extend(embeddings)
            else:
                embeddings = await self._embed_openai(batch)
                all_embeddings.extend(embeddings)
                self.active_model = "openai"

            done = i + len(batch)
            if done % (self.batch_size * 10) == 0 or done == total:
                elapsed = time.time() - start
                rate = done / elapsed if elapsed > 0 else 0
                eta = (total - done) / rate if rate > 0 else 0
                logger.info(
                    f"Embedded {done}/{total} ({done*100//total}%) "
                    f"| {rate:.0f} texts/s | ETA {eta:.0f}s"
                )

        elapsed = time.time() - start
        logger.info(
            f"Embedded {total} texts in {elapsed:.1f}s "
            f"using {self.active_model} (est. ${self._estimate_cost(texts):.4f})"
        )
        return all_embeddings

    async def embed_query(self, text: str) -> List[float]:
        """Single query embedding — uses same model as batch."""
        results = await self.embed_batch([text], model=self.active_model)
        return results[0]

    async def _embed_nvidia(self, texts: List[str]) -> List[List[float]]:
        """Embed using NVIDIA NIM API."""
        response = await self.nvidia_client.embeddings.create(
            model=settings.NVIDIA_EMBEDDING_MODEL,
            input=texts,
            encoding_format="float",
            extra_body={"input_type": "passage", "truncate": "END"},
        )
        return [item.embedding for item in response.data]

    async def _embed_openai(self, texts: List[str]) -> List[List[float]]:
        """Embed using OpenAI with dimension truncation."""
        response = await self.openai_client.embeddings.create(
            model=settings.OPENAI_EMBEDDING_MODEL,
            input=texts,
            dimensions=self.dim,
        )
        return [item.embedding for item in response.data]

    def detect_drift(
        self,
        old_sample_embeddings: List[List[float]],
        new_sample_embeddings: List[List[float]],
    ) -> float:
        if not old_sample_embeddings or not new_sample_embeddings:
            return 1.0

        similarities = []
        for old, new in zip(old_sample_embeddings, new_sample_embeddings):
            old_arr = np.array(old)
            new_arr = np.array(new)
            norm_old = np.linalg.norm(old_arr)
            norm_new = np.linalg.norm(new_arr)
            if norm_old == 0 or norm_new == 0:
                similarities.append(0.0)
            else:
                similarities.append(
                    float(np.dot(old_arr, new_arr) / (norm_old * norm_new))
                )

        avg_sim = sum(similarities) / len(similarities)
        logger.info(f"Embedding drift check: avg similarity = {avg_sim:.4f}")
        return avg_sim

    def _estimate_cost(self, texts: List[str]) -> float:
        total_chars = sum(len(t) for t in texts)
        tokens_est = total_chars / 4
        if self.active_model == "nvidia":
            return tokens_est * 0.0001 / 1000
        else:
            return tokens_est * 0.00013 / 1000
