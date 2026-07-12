"""Health check endpoint."""

import logging
import time

from fastapi import APIRouter
from redis.asyncio import Redis
from sqlalchemy import select, func, text

from app.config import settings
from app.models.database import engine, AsyncSessionLocal
from app.models.project import Project
from app.models.pipeline_run import PipelineRun

logger = logging.getLogger(__name__)

router = APIRouter(tags=["Health"])

# Track application start time
_APP_START_TIME = time.time()


@router.get("/health")
async def health_check():
    """Return service health status including database and redis connectivity,
    uptime, active pipelines count, and total projects count."""
    db_status = "disconnected"
    redis_status = "disconnected"
    active_pipelines = 0
    total_projects = 0

    # Check database
    try:
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
        db_status = "connected"
    except Exception as exc:
        logger.warning("[Health] Database check failed: %s", exc)

    # Query active pipelines and total projects
    try:
        async with AsyncSessionLocal() as db:
            # Count active pipeline runs
            pipeline_result = await db.execute(
                select(func.count(PipelineRun.id)).where(
                    PipelineRun.status == "running"
                )
            )
            active_pipelines = pipeline_result.scalar() or 0

            # Count total projects
            project_result = await db.execute(
                select(func.count(Project.id))
            )
            total_projects = project_result.scalar() or 0
    except Exception as exc:
        logger.warning("[Health] Project/pipeline count query failed: %s", exc)

    # Check Redis
    try:
        redis = Redis.from_url(settings.REDIS_URL, decode_responses=True)
        await redis.ping()
        redis_status = "connected"
        await redis.aclose()
    except Exception as exc:
        logger.warning("[Health] Redis check failed: %s", exc)

    uptime_seconds = round(time.time() - _APP_START_TIME, 1)

    return {
        "status": "ok",
        "version": "0.1.0",
        "uptime_seconds": uptime_seconds,
        "active_pipelines": active_pipelines,
        "total_projects": total_projects,
        "services": {
            "database": db_status,
            "redis": redis_status,
        },
    }
