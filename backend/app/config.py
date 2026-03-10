from pydantic_settings import BaseSettings
from typing import Optional


class Settings(BaseSettings):
    # LLM APIs
    OPENAI_API_KEY: str = ""
    GROQ_API_KEY: str = ""
    NVIDIA_NIM_API_KEY: str = ""

    # Models
    OPENAI_MODEL: str = "gpt-4o"
    OPENAI_EMBEDDING_MODEL: str = "text-embedding-3-large"
    GROQ_MODEL: str = "llama-3.3-70b-versatile"
    NVIDIA_EMBEDDING_MODEL: str = "nvidia/nv-embedqa-e5-v5"
    NVIDIA_RERANKER_MODEL: str = "nvidia/nv-rerankqa-mistral-4b-v3"

    # Infra
    POSTGRES_URL: str = "postgresql+asyncpg://plivo:plivo@postgres:5432/plivo_intelligence"
    POSTGRES_URL_SYNC: str = "postgresql://plivo:plivo@postgres:5432/plivo_intelligence"
    QDRANT_URL: str = "http://qdrant:6333"
    REDIS_URL: str = "redis://redis:6379/0"
    QDRANT_COLLECTION: str = "plivo_tickets"

    # Pipeline
    CHUNK_SIZE: int = 512
    CHUNK_OVERLAP: int = 64
    EMBEDDING_BATCH_SIZE: int = 2048
    EMBEDDING_DIM: int = 1024
    SIMILARITY_TOP_K: int = 20
    RERANKER_TOP_K: int = 6

    # Feature Flags
    ENABLE_GROQ_FALLBACK: bool = True
    ENABLE_NVIDIA_RERANKER: bool = True
    ENABLE_SSE_STREAMING: bool = True

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


settings = Settings()
