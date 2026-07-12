"""Server-Sent Events endpoint for real-time pipeline status updates."""

import asyncio
import logging
import uuid
from typing import AsyncGenerator

from fastapi import APIRouter, Depends, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sse_starlette.sse import EventSourceResponse

from app.models.database import get_db
from app.models.project import Project
from app.pipeline.event_bus import get_event_bus, PipelineEvent

logger = logging.getLogger(__name__)

router = APIRouter()


async def _event_generator(
    project_id: str, request: Request
) -> AsyncGenerator[dict, None]:
    """Generate SSE events for a pipeline run.

    Subscribes to the event bus for the given project and yields events
    until the pipeline completes, errors, or the client disconnects.
    """
    event_bus = get_event_bus()
    queue: asyncio.Queue[PipelineEvent] = asyncio.Queue()

    # Subscribe to events for this project
    await event_bus.subscribe(project_id, queue)

    try:
        while True:
            # Check if client disconnected
            if await request.is_disconnected():
                logger.info("[SSE] Client disconnected for project %s", project_id)
                break

            try:
                # Wait for next event with timeout to periodically check disconnect
                event = await asyncio.wait_for(queue.get(), timeout=30.0)

                yield {
                    "event": event.event_type,
                    "data": event.to_json(),
                }

                # If this is a terminal event, stop streaming
                if event.event_type in ("complete", "error"):
                    break

            except asyncio.TimeoutError:
                # Send keepalive comment to prevent connection timeout
                yield {"event": "keepalive", "data": ""}

    finally:
        await event_bus.unsubscribe(project_id, queue)
        logger.info("[SSE] Unsubscribed from events for project %s", project_id)


@router.get("/projects/{project_id}/pipeline/events")
async def pipeline_events(
    project_id: str,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    """Stream pipeline progress events via Server-Sent Events.

    Events emitted:
        - stage_change: {stage, progress, message} - when pipeline transitions stages
        - complete: {result} - when pipeline finishes successfully
        - error: {message} - when pipeline encounters a fatal error
        - keepalive: empty - periodic heartbeat to keep connection alive

    The connection is held open until the pipeline completes/errors or
    the client disconnects.
    """
    # Validate project exists
    try:
        proj_uuid = uuid.UUID(project_id)
    except ValueError:
        return {
            "status": 400,
            "message": f"Invalid project_id format: {project_id}",
            "data": None,
        }

    result = await db.execute(select(Project).where(Project.id == proj_uuid))
    project = result.scalar_one_or_none()

    if not project:
        return {
            "status": 404,
            "message": f"Project {project_id} not found",
            "data": None,
        }

    return EventSourceResponse(_event_generator(project_id, request))
