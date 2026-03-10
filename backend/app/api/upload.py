import logging
import os
import uuid

import aiofiles
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.dependencies import get_db
from app.models.database import PipelineRun
from app.models.schemas import ErrorResponse, PipelineStatus, UploadResponse

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api", tags=["upload"])

UPLOAD_DIR = "/tmp/uploads"
MAX_FILE_SIZE = 100 * 1024 * 1024  # 100MB
DEFAULT_CSV_PATH = "/data/Zendesk_tix.csv"


@router.post("/upload", response_model=UploadResponse)
async def upload_csv(
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
):
    """Upload a CSV file and trigger the ingestion pipeline."""
    # Validate file type
    if not file.filename or not file.filename.endswith(".csv"):
        raise HTTPException(status_code=400, detail="Only CSV files are accepted")

    # Validate file size
    contents = await file.read()
    if len(contents) > MAX_FILE_SIZE:
        raise HTTPException(status_code=400, detail="File exceeds 100MB limit")

    # Save file
    run_id = str(uuid.uuid4())[:12]
    os.makedirs(UPLOAD_DIR, exist_ok=True)
    file_path = os.path.join(UPLOAD_DIR, f"{run_id}.csv")

    async with aiofiles.open(file_path, "wb") as f:
        await f.write(contents)

    # Create pipeline run record
    pipeline_run = PipelineRun(
        run_id=run_id,
        status="PENDING",
        file_path=file_path,
    )
    db.add(pipeline_run)
    await db.commit()

    # Dispatch Celery task
    from app.workers.celery_app import run_ingestion_pipeline
    run_ingestion_pipeline.delay(run_id, file_path)

    logger.info(f"Pipeline {run_id} queued for file {file.filename}")

    return UploadResponse(
        run_id=run_id,
        status="queued",
        message=f"Pipeline started. Track progress at /api/pipeline/status/{run_id}",
    )


@router.post("/ingest", response_model=UploadResponse)
async def ingest_default_csv(
    db: AsyncSession = Depends(get_db),
):
    """Trigger pipeline on the pre-mounted default CSV (no upload needed)."""
    if not os.path.exists(DEFAULT_CSV_PATH):
        raise HTTPException(status_code=404, detail=f"Default CSV not found at {DEFAULT_CSV_PATH}")

    run_id = str(uuid.uuid4())[:12]

    pipeline_run = PipelineRun(
        run_id=run_id,
        status="PENDING",
        file_path=DEFAULT_CSV_PATH,
    )
    db.add(pipeline_run)
    await db.commit()

    from app.workers.celery_app import run_ingestion_pipeline
    run_ingestion_pipeline.delay(run_id, DEFAULT_CSV_PATH)

    logger.info(f"Pipeline {run_id} queued for default CSV {DEFAULT_CSV_PATH}")

    return UploadResponse(
        run_id=run_id,
        status="queued",
        message=f"Pipeline started on default CSV. Track at /api/pipeline/status/{run_id}",
    )


@router.get("/pipeline/status/{run_id}", response_model=PipelineStatus)
async def get_pipeline_status(
    run_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Return pipeline run status and progress."""
    stmt = select(PipelineRun).where(PipelineRun.run_id == run_id)
    result = await db.execute(stmt)
    run = result.scalar_one_or_none()

    if not run:
        raise HTTPException(status_code=404, detail=f"Pipeline run {run_id} not found")

    return PipelineStatus(
        run_id=run.run_id,
        status=run.status,
        progress_pct=run.progress_pct or 0,
        stats=run.stats,
        error=run.error,
        started_at=run.started_at,
        completed_at=run.completed_at,
    )


@router.get("/pipeline/stream/{run_id}")
async def stream_pipeline_status(run_id: str):
    """SSE endpoint streaming pipeline progress events."""
    import asyncio
    import json
    from fastapi.responses import StreamingResponse
    from app.dependencies import get_redis

    redis = get_redis()

    async def event_generator():
        pubsub = redis.pubsub()
        await pubsub.subscribe(f"pipeline:{run_id}")

        try:
            while True:
                message = await pubsub.get_message(
                    ignore_subscribe_messages=True, timeout=1.0
                )
                if message and message["type"] == "message":
                    data = message["data"]
                    yield f"data: {data}\n\n"
                    parsed = json.loads(data)
                    if parsed.get("type") == "complete":
                        break
                else:
                    yield f"data: {json.dumps({'type': 'heartbeat'})}\n\n"
                    await asyncio.sleep(1)
        finally:
            await pubsub.unsubscribe(f"pipeline:{run_id}")
            await pubsub.close()

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
