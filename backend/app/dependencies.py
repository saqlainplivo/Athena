import logging
from contextlib import asynccontextmanager
from typing import AsyncGenerator

import redis.asyncio as aioredis
from openai import AsyncOpenAI
from groq import AsyncGroq
from qdrant_client import AsyncQdrantClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.config import settings

logger = logging.getLogger(__name__)

# --- Database ---
engine = create_async_engine(
    settings.POSTGRES_URL,
    echo=False,
    pool_size=20,
    max_overflow=10,
)

async_session_factory = async_sessionmaker(
    engine, class_=AsyncSession, expire_on_commit=False
)


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    async with async_session_factory() as session:
        try:
            yield session
        finally:
            await session.close()


# --- Redis ---
redis_pool = aioredis.ConnectionPool.from_url(
    settings.REDIS_URL, max_connections=20, decode_responses=True
)


def get_redis() -> aioredis.Redis:
    return aioredis.Redis(connection_pool=redis_pool)


# --- Qdrant ---
_qdrant_client: AsyncQdrantClient | None = None


async def get_qdrant() -> AsyncQdrantClient:
    global _qdrant_client
    if _qdrant_client is None:
        _qdrant_client = AsyncQdrantClient(url=settings.QDRANT_URL)
    return _qdrant_client


# --- LLM Clients ---
def get_openai() -> AsyncOpenAI:
    return AsyncOpenAI(api_key=settings.OPENAI_API_KEY)


def get_groq() -> AsyncGroq:
    return AsyncGroq(api_key=settings.GROQ_API_KEY)


def get_nvidia_client() -> AsyncOpenAI:
    """NVIDIA NIM uses OpenAI-compatible API."""
    return AsyncOpenAI(
        api_key=settings.NVIDIA_NIM_API_KEY,
        base_url="https://integrate.api.nvidia.com/v1",
    )


@asynccontextmanager
async def lifespan_resources():
    """Initialize and cleanup shared resources."""
    logger.info("Initializing application resources")
    yield
    global _qdrant_client
    if _qdrant_client:
        await _qdrant_client.close()
        _qdrant_client = None
    await engine.dispose()
    await redis_pool.aclose()
    logger.info("Application resources cleaned up")
