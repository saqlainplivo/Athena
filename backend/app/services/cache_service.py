import json
import logging
from typing import Any, Optional

import redis.asyncio as aioredis

logger = logging.getLogger(__name__)

DEFAULT_TTL = 3600  # 1 hour


class CacheService:
    """Redis caching layer for analytics and chat responses."""

    def __init__(self, redis_client: aioredis.Redis):
        self.redis = redis_client

    async def get(self, key: str) -> Optional[Any]:
        """Get cached value."""
        data = await self.redis.get(f"cache:{key}")
        if data:
            return json.loads(data)
        return None

    async def set(self, key: str, value: Any, ttl: int = DEFAULT_TTL):
        """Set cached value with TTL."""
        await self.redis.set(f"cache:{key}", json.dumps(value, default=str), ex=ttl)

    async def invalidate(self, pattern: str = "cache:*"):
        """Invalidate all keys matching pattern."""
        count = 0
        async for key in self.redis.scan_iter(pattern):
            await self.redis.delete(key)
            count += 1
        logger.info(f"Invalidated {count} cache keys matching {pattern}")

    async def get_or_compute(self, key: str, compute_fn, ttl: int = DEFAULT_TTL) -> Any:
        """Get from cache or compute and store."""
        cached = await self.get(key)
        if cached is not None:
            return cached

        result = await compute_fn()
        await self.set(key, result, ttl)
        return result
