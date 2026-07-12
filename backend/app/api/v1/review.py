"""Review, publish, and regenerate endpoints."""

import json
import logging
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

import aiofiles
from fastapi import APIRouter, BackgroundTasks, Depends
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm.attributes import flag_modified

from app.config import settings
from app.models.database import get_db, AsyncSessionLocal
from app.models.project import Project
from app.models.pipeline_run import PipelineRun
from app.pipeline.orchestrator import PipelineOrchestrator
from app.pipeline.state import PipelineStage, STAGE_ORDER
from app.pipeline.event_bus import get_event_bus

logger = logging.getLogger(__name__)

router = APIRouter()


class UpdateFlagRequest(BaseModel):
    """Request body for updating a review flag action."""

    action: str  # "accepted" | "dismissed" | "flagged"


class RegenerateRequest(BaseModel):
    """Request body for regeneration with optional instructions."""

    instructions: Optional[str] = None
    from_stage: Optional[str] = "drafting"


@router.put("/projects/{project_id}/review/flags/{flag_id}")
async def update_review_flag(
    project_id: str,
    flag_id: str,
    request: UpdateFlagRequest,
    db: AsyncSession = Depends(get_db),
):
    """Update the status of a review flag.

    Args:
        project_id: UUID of the project.
        flag_id: ID of the flag to update.
        request: The action to apply (accepted, dismissed, flagged).

    Returns:
        200 with the updated flag status.
    """
    try:
        proj_uuid = uuid.UUID(project_id)
    except ValueError:
        return {
            "status": 400,
            "message": f"Invalid project_id format: {project_id}",
            "data": None,
        }

    # Get the latest pipeline run for the project
    result = await db.execute(
        select(PipelineRun)
        .where(PipelineRun.project_id == proj_uuid)
        .order_by(PipelineRun.started_at.desc())
        .limit(1)
    )
    run = result.scalar_one_or_none()

    if not run:
        return {
            "status": 404,
            "message": f"No pipeline run found for project {project_id}",
            "data": None,
        }

    # Update the flag in the review_flags JSON
    review_flags = run.review_flags or {}

    # Store flag decisions in a dedicated section
    if "flag_decisions" not in review_flags:
        review_flags["flag_decisions"] = {}

    review_flags["flag_decisions"][flag_id] = {
        "action": request.action,
    }

    run.review_flags = review_flags
    flag_modified(run, "review_flags")
    await db.commit()

    logger.info(
        "[Review] Updated flag %s to '%s' for project %s",
        flag_id, request.action, project_id,
    )

    return {
        "status": 200,
        "message": "Flag updated",
        "data": {
            "flag_id": flag_id,
            "status": request.action,
        },
    }


@router.post("/projects/{project_id}/publish", status_code=200)
async def publish_project(
    project_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Publish a completed project.

    Marks the project status as 'published' and returns a reference URL.

    Args:
        project_id: UUID of the project.

    Returns:
        200 with the project_id and published_url.
    """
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

    # Verify project has a completed pipeline run
    run_result = await db.execute(
        select(PipelineRun)
        .where(PipelineRun.project_id == proj_uuid)
        .where(PipelineRun.status == "completed")
        .order_by(PipelineRun.started_at.desc())
        .limit(1)
    )
    run = run_result.scalar_one_or_none()

    if not run:
        return {
            "status": 409,
            "message": "Cannot publish: no completed pipeline run for this project.",
            "data": None,
        }

    # Mark as published
    project.status = "published"
    await db.commit()

    logger.info("[Review] Published project %s", project_id)

    # In production this would return an actual published URL
    published_url = f"/projects/{project_id}/published"

    return {
        "status": 200,
        "message": "Project published successfully",
        "data": {
            "project_id": project_id,
            "published_url": published_url,
        },
    }


@router.post("/projects/{project_id}/regenerate", status_code=202)
async def regenerate_draft(
    project_id: str,
    request: RegenerateRequest,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
):
    """Request a draft regeneration.

    Loads context from the previous pipeline run and re-runs the pipeline
    from the specified stage (defaults to drafting). If refinement
    instructions are provided, they are injected into the drafting agent's
    review_feedback field so the draft is steered accordingly.

    Args:
        project_id: UUID of the project.
        request: Optional refinement instructions and from_stage.

    Returns:
        202 with the new run_id.
    """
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

    # Get the most recent completed (or failed) pipeline run
    run_result = await db.execute(
        select(PipelineRun)
        .where(PipelineRun.project_id == proj_uuid)
        .order_by(PipelineRun.started_at.desc())
        .limit(1)
    )
    last_run = run_result.scalar_one_or_none()

    if not last_run:
        return {
            "status": 404,
            "message": f"No previous pipeline run found for project {project_id}. Start a pipeline first.",
            "data": None,
        }

    # Prevent regeneration while a pipeline is already running
    if last_run.status == "running":
        return {
            "status": 409,
            "message": "A pipeline is already running for this project. Cancel it or wait for completion.",
            "data": {
                "run_id": str(last_run.id),
                "current_stage": last_run.current_stage,
            },
        }

    # Determine the stage to resume from
    from_stage_value = request.from_stage or "drafting"
    resume_stage = None
    for s in STAGE_ORDER:
        if s.value == from_stage_value:
            resume_stage = s
            break

    if not resume_stage:
        return {
            "status": 400,
            "message": f"Invalid from_stage value: '{from_stage_value}'. "
                       f"Valid stages: {[s.value for s in STAGE_ORDER]}",
            "data": None,
        }

    # Load the persisted pipeline context from disk
    context_file = Path(settings.STORAGE_PATH) / project_id / "pipeline_context.json"
    resume_context = None

    if context_file.exists():
        try:
            async with aiofiles.open(context_file, mode="r", encoding="utf-8") as f:
                resume_context = json.loads(await f.read())
        except Exception as exc:
            logger.warning(
                "[Review] Could not load pipeline context from %s: %s",
                context_file, exc,
            )

    # Fall back to the context stored in the last run's result
    if not resume_context and last_run.result and isinstance(last_run.result, dict):
        resume_context = last_run.result.get("_resume_context")

    # If we still have no context and the user wants to resume from a stage
    # other than intake, we cannot proceed without prior context
    if not resume_context and resume_stage != PipelineStage.INTAKE:
        return {
            "status": 409,
            "message": "No saved context from a previous run. Cannot regenerate from "
                       f"'{from_stage_value}'. Use from_stage='intake' to start fresh.",
            "data": None,
        }

    # Inject regeneration instructions into the context as review_feedback
    # so the drafting agent uses them
    if resume_context and request.instructions:
        resume_context["review_feedback"] = (
            f"User regeneration instructions:\n{request.instructions}"
        )

    # Store regeneration instructions in the writing brief for audit
    if request.instructions:
        brief = project.writing_brief or {}
        brief["regeneration_instructions"] = request.instructions
        project.writing_brief = brief
        flag_modified(project, "writing_brief")

    # Create new pipeline run record linked to the parent
    run_id = uuid.uuid4()
    pipeline_run = PipelineRun(
        id=run_id,
        project_id=proj_uuid,
        parent_run_id=last_run.id,
        status="running",
        current_stage=resume_stage.value,
        progress_percent=0,
        started_at=datetime.now(timezone.utc),
        stages_log=[],
    )
    db.add(pipeline_run)

    # Update project status
    project.status = "processing"
    await db.commit()

    logger.info(
        "[Review] Regeneration started for project %s from stage '%s' "
        "(new run %s, parent run %s, instructions: %s)",
        project_id, resume_stage.value, run_id, last_run.id,
        bool(request.instructions),
    )

    # Capture values for background task
    file_path = project.source_file_path
    brief = dict(project.writing_brief or {})
    run_id_str = str(run_id)

    async def _run_regeneration():
        """Background task that re-runs the pipeline from the specified stage."""
        event_bus = get_event_bus()
        orchestrator = PipelineOrchestrator(
            project_id=project_id,
            file_path=file_path,
            writing_brief=brief,
            event_bus=event_bus,
            resume_from_stage=resume_stage,
            resume_context=resume_context,
        )

        async with AsyncSessionLocal() as bg_db:
            try:
                final_state = await orchestrator.run()

                # Update pipeline run with results
                run_query = await bg_db.execute(
                    select(PipelineRun).where(PipelineRun.id == uuid.UUID(run_id_str))
                )
                run_record = run_query.scalar_one_or_none()
                if run_record:
                    if final_state.current_stage == PipelineStage.COMPLETE:
                        run_record.status = "completed"
                        run_record.current_stage = PipelineStage.COMPLETE.value
                        run_record.progress_percent = 100
                        run_record.result = final_state.result
                        run_record.final_document = (final_state.result or {}).get("final_document", "")
                        run_record.review_flags = {
                            "technical_review": (final_state.result or {}).get("technical_review", {}),
                            "editorial_review": (final_state.result or {}).get("editorial_review", {}),
                        }
                    elif final_state.error and "cancelled" in final_state.error.lower():
                        run_record.status = "cancelled"
                        run_record.current_stage = final_state.current_stage.value
                        run_record.error_message = final_state.error
                        if final_state.context:
                            run_record.result = final_state.context
                            flag_modified(run_record, "result")
                    else:
                        run_record.status = "failed"
                        run_record.current_stage = final_state.current_stage.value
                        run_record.error_message = final_state.error
                        if final_state.context:
                            run_record.result = final_state.context
                            flag_modified(run_record, "result")

                    run_record.completed_at = datetime.now(timezone.utc)
                    run_record.stages_log = orchestrator.stages_log
                    run_record.progress_percent = orchestrator.progress_percent
                    flag_modified(run_record, "stages_log")
                    flag_modified(run_record, "review_flags")

                # Update project status
                proj_result = await bg_db.execute(
                    select(Project).where(Project.id == proj_uuid)
                )
                proj_record = proj_result.scalar_one_or_none()
                if proj_record:
                    if final_state.current_stage == PipelineStage.COMPLETE:
                        proj_record.status = "completed"
                    elif final_state.error and "cancelled" in final_state.error.lower():
                        proj_record.status = "cancelled"
                    else:
                        proj_record.status = "failed"

                await bg_db.commit()

            except Exception as exc:
                logger.exception(
                    "[Review] Regeneration pipeline run %s failed", run_id_str
                )

                run_query = await bg_db.execute(
                    select(PipelineRun).where(PipelineRun.id == uuid.UUID(run_id_str))
                )
                run_record = run_query.scalar_one_or_none()
                if run_record:
                    run_record.status = "failed"
                    run_record.error_message = str(exc)
                    run_record.completed_at = datetime.now(timezone.utc)

                proj_result = await bg_db.execute(
                    select(Project).where(Project.id == proj_uuid)
                )
                proj_record = proj_result.scalar_one_or_none()
                if proj_record:
                    proj_record.status = "failed"

                await bg_db.commit()

                await event_bus.emit_error(
                    project_id=project_id,
                    message=str(exc),
                )

    background_tasks.add_task(_run_regeneration)

    return {
        "status": 202,
        "message": f"Regeneration started from stage '{resume_stage.value}'",
        "data": {
            "run_id": str(run_id),
            "project_id": project_id,
            "status": "running",
            "from_stage": resume_stage.value,
            "parent_run_id": str(last_run.id),
        },
    }
