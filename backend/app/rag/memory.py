import json
import logging
from datetime import datetime
from typing import Any, Dict, List, Optional

import redis.asyncio as aioredis

logger = logging.getLogger(__name__)

MEMORY_TTL = 7200  # 2 hours
MAX_TURNS = 10


class ConversationMemory:
    """Redis-backed sliding window conversation memory."""

    def __init__(self, redis_client: aioredis.Redis):
        self.redis = redis_client

    def _key(self, session_id: str) -> str:
        return f"conv:{session_id}"

    async def add_turn(
        self,
        session_id: str,
        user_msg: str,
        assistant_msg: str,
        metadata: Optional[Dict[str, Any]] = None,
    ):
        """Store a conversation turn."""
        key = self._key(session_id)

        turn = {
            "user": user_msg,
            "assistant": assistant_msg,
            "timestamp": datetime.utcnow().isoformat(),
            "metadata": metadata or {},
        }

        history = await self.get_history(session_id)
        history.append(turn)

        # Sliding window: keep only last N turns
        if len(history) > MAX_TURNS:
            history = history[-MAX_TURNS:]

        await self.redis.set(key, json.dumps(history), ex=MEMORY_TTL)
        logger.debug(f"Stored turn for session {session_id}, total turns: {len(history)}")

    async def get_history(self, session_id: str) -> List[dict]:
        """Get conversation history for a session."""
        key = self._key(session_id)
        data = await self.redis.get(key)
        if data:
            return json.loads(data)
        return []

    async def clear(self, session_id: str):
        """Clear conversation history for a session."""
        key = self._key(session_id)
        await self.redis.delete(key)
        logger.info(f"Cleared conversation memory for session {session_id}")
