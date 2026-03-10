import logging
import sys
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api import analytics, chat, upload
from app.dependencies import lifespan_resources
from app.models.schemas import ErrorResponse

# Configure structured logging
logging.basicConfig(
    level=logging.INFO,
    format='{"time":"%(asctime)s","level":"%(levelname)s","logger":"%(name)s","message":"%(message)s"}',
    handlers=[logging.StreamHandler(sys.stdout)],
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Starting Plivo Support Intelligence Platform")
    async with lifespan_resources():
        # Run migrations on startup
        try:
            from sqlalchemy import text
            from app.dependencies import engine
            async with engine.begin() as conn:
                await conn.execute(text("SELECT 1"))
            logger.info("Database connection verified")
        except Exception as e:
            logger.warning(f"Database check failed: {e}")
        yield
    logger.info("Shutting down Plivo Support Intelligence Platform")


app = FastAPI(
    title="Plivo Support Intelligence",
    description="AI-powered support ticket analytics and RAG query platform",
    version="1.0.0",
    lifespan=lifespan,
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://localhost:5173", "*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Routers
app.include_router(upload.router)
app.include_router(chat.router)
app.include_router(analytics.router)


# Global error handler
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.error(f"Unhandled error: {exc}", exc_info=True)
    return JSONResponse(
        status_code=500,
        content=ErrorResponse(
            error="Internal Server Error",
            detail=str(exc),
            code=500,
        ).model_dump(),
    )


@app.get("/health")
async def health():
    return {"status": "healthy", "service": "plivo-intelligence"}


@app.get("/api/filters")
async def get_filter_options(
    db=None,
):
    """Return available filter values for the frontend dropdowns."""
    from sqlalchemy.ext.asyncio import AsyncSession
    from app.dependencies import get_db
    from app.services.analytics_service import AnalyticsService

    async for session in get_db():
        service = AnalyticsService(session)
        return {
            "products": await service.get_products_list(),
            "assignees": await service.get_assignees_list(),
            "shifts": await service.get_shifts_list(),
        }
