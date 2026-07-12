"""Pipeline control endpoints — start, status, cancel, retry, and result."""

import logging
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, BackgroundTasks
from pydantic import BaseModel
from typing import Optional
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm.attributes import flag_modified

from app.models.database import get_db, AsyncSessionLocal
from app.models.project import Project
from app.models.pipeline_run import PipelineRun
from app.pipeline.orchestrator import PipelineOrchestrator
from app.pipeline.state import PipelineStage, STAGE_ORDER
from app.pipeline.event_bus import get_event_bus

logger = logging.getLogger(__name__)

router = APIRouter()


@router.post("/projects/{project_id}/pipeline/start", status_code=202)
async def start_pipeline(
    project_id: str,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
):
    """Start the document processing pipeline for a project.

    Validates the project exists and has a writing_brief, then launches
    the pipeline as a background task. Returns immediately with 202 and
    a run_id for tracking.

    The frontend can then poll GET /status or subscribe to GET /events.
    """
    # Validate project_id format
    try:
        proj_uuid = uuid.UUID(project_id)
    except ValueError:
        return {
            "status": 400,
            "message": f"Invalid project_id format: {project_id}",
            "data": None,
        }

    # Validate project exists
    result = await db.execute(select(Project).where(Project.id == str(proj_uuid)))
    project = result.scalar_one_or_none()
    if not project:
        return {
            "status": 404,
            "message": f"Project {project_id} not found",
            "data": None,
        }

    # Validate project has a writing brief
    writing_brief = project.writing_brief or {}
    if not writing_brief or not writing_brief.get("tone") or not writing_brief.get("audience"):
        return {
            "status": 400,
            "message": "Project must have a writing brief with at least 'tone' and 'audience' before starting the pipeline. Submit via POST /questionnaire first.",
            "data": None,
        }

    # --- Prevent duplicate pipeline runs ---
    existing_run_result = await db.execute(
        select(PipelineRun)
        .where(PipelineRun.project_id == str(proj_uuid))
        .where(PipelineRun.status == "running")
        .limit(1)
    )
    existing_run = existing_run_result.scalar_one_or_none()
    if existing_run:
        return {
            "status": 409,
            "message": "A pipeline is already running for this project. Cancel it or wait for completion.",
            "data": {
                "run_id": str(existing_run.id),
                "current_stage": existing_run.current_stage,
                "progress_percent": existing_run.progress_percent,
            },
        }

    # Create pipeline run record
    run_id = uuid.uuid4()
    pipeline_run = PipelineRun(
        id=str(run_id),
        project_id=str(proj_uuid),
        status="running",
        current_stage=PipelineStage.INTAKE.value,
        progress_percent=0,
        started_at=datetime.now(timezone.utc),
        stages_log=[],
    )
    db.add(pipeline_run)

    # Update project status
    project.status = "processing"
    await db.commit()

    logger.info("[Pipeline] Starting pipeline run %s for project %s", run_id, project_id)

    # Capture values needed by the background task
    file_path = project.source_file_path
    brief = dict(writing_brief)
    run_id_str = str(run_id)

    async def _run_pipeline():
        """Background task that executes the pipeline and updates the DB."""
        event_bus = get_event_bus()
        orchestrator = PipelineOrchestrator(
            project_id=project_id,
            file_path=file_path,
            writing_brief=brief,
            event_bus=event_bus,
        )

        # Use a fresh DB session (the request session is closed by now)
        async with AsyncSessionLocal() as bg_db:
            try:
                final_state = await orchestrator.run()

                # Update pipeline run with results
                run_result = await bg_db.execute(
                    select(PipelineRun).where(PipelineRun.id == run_id_str)
                )
                run_record = run_result.scalar_one_or_none()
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
                        # Save partial results even on cancellation
                        if final_state.context:
                            run_record.result = final_state.context
                            flag_modified(run_record, "result")
                    else:
                        run_record.status = "failed"
                        run_record.current_stage = final_state.current_stage.value
                        run_record.error_message = final_state.error
                        # Save partial results on failure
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
                    select(Project).where(Project.id == str(proj_uuid))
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
                logger.exception("[Pipeline] Background pipeline run %s failed", run_id_str)

                # Update run record with error
                run_result = await bg_db.execute(
                    select(PipelineRun).where(PipelineRun.id == run_id_str)
                )
                run_record = run_result.scalar_one_or_none()
                if run_record:
                    run_record.status = "failed"
                    run_record.error_message = str(exc)
                    run_record.completed_at = datetime.now(timezone.utc)

                # Update project status
                proj_result = await bg_db.execute(
                    select(Project).where(Project.id == str(proj_uuid))
                )
                proj_record = proj_result.scalar_one_or_none()
                if proj_record:
                    proj_record.status = "failed"

                await bg_db.commit()

                # Emit error event
                await event_bus.emit_error(
                    project_id=project_id,
                    message=str(exc),
                )

    # Launch as background task — returns immediately
    background_tasks.add_task(_run_pipeline)

    return {
        "status": 202,
        "message": "Pipeline started",
        "data": {
            "run_id": str(run_id),
            "project_id": project_id,
            "status": "running",
            "current_stage": PipelineStage.INTAKE.value,
        },
    }


@router.post("/projects/{project_id}/pipeline/cancel")
async def cancel_pipeline(
    project_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Cancel a running pipeline for a project.

    Sets a cancellation flag that the orchestrator checks between stages.
    The pipeline will stop at the next stage boundary and mark itself as cancelled.
    """
    # Validate project_id format
    try:
        proj_uuid = uuid.UUID(project_id)
    except ValueError:
        return {
            "status": 400,
            "message": f"Invalid project_id format: {project_id}",
            "data": None,
        }

    # Check there is actually a running pipeline
    result = await db.execute(
        select(PipelineRun)
        .where(PipelineRun.project_id == str(proj_uuid))
        .where(PipelineRun.status == "running")
        .limit(1)
    )
    run = result.scalar_one_or_none()

    if not run:
        return {
            "status": 404,
            "message": f"No running pipeline found for project {project_id}",
            "data": None,
        }

    # Set the cancellation flag on the orchestrator
    PipelineOrchestrator.cancel(project_id)

    logger.info("[Pipeline] Cancellation requested for project %s (run %s)", project_id, run.id)

    return {
        "status": 200,
        "message": "Pipeline cancellation requested. The pipeline will stop at the next stage boundary.",
        "data": {
            "run_id": str(run.id),
            "project_id": project_id,
            "status": "cancelling",
        },
    }


@router.post("/projects/{project_id}/pipeline/retry", status_code=202)
async def retry_pipeline(
    project_id: str,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
):
    """Retry a failed pipeline from the stage it failed at.

    Only works when the most recent pipeline run status is 'failed'.
    Creates a new PipelineRun and resumes from the failed stage using
    the saved partial context.
    """
    # Validate project_id format
    try:
        proj_uuid = uuid.UUID(project_id)
    except ValueError:
        return {
            "status": 400,
            "message": f"Invalid project_id format: {project_id}",
            "data": None,
        }

    # Validate project exists
    result = await db.execute(select(Project).where(Project.id == str(proj_uuid)))
    project = result.scalar_one_or_none()
    if not project:
        return {
            "status": 404,
            "message": f"Project {project_id} not found",
            "data": None,
        }

    # Get the most recent pipeline run
    run_result = await db.execute(
        select(PipelineRun)
        .where(PipelineRun.project_id == str(proj_uuid))
        .order_by(PipelineRun.started_at.desc())
        .limit(1)
    )
    last_run = run_result.scalar_one_or_none()

    if not last_run:
        return {
            "status": 404,
            "message": f"No pipeline run found for project {project_id}",
            "data": None,
        }

    if last_run.status not in ("failed", "cancelled"):
        return {
            "status": 409,
            "message": f"Pipeline retry is only available for failed or cancelled runs. Current status: {last_run.status}",
            "data": {
                "run_id": str(last_run.id),
                "status": last_run.status,
            },
        }

    # Determine the stage to resume from
    failed_stage_value = last_run.current_stage
    resume_stage = None
    for s in STAGE_ORDER:
        if s.value == failed_stage_value:
            resume_stage = s
            break

    if not resume_stage:
        # If the failed stage is not in STAGE_ORDER (e.g., "failed" terminal state),
        # try to determine the last completed stage and resume from the next one
        completed_stages = [entry["stage"] for entry in (last_run.stages_log or [])]
        if completed_stages:
            last_completed_value = completed_stages[-1]
            for idx, s in enumerate(STAGE_ORDER):
                if s.value == last_completed_value and idx + 1 < len(STAGE_ORDER):
                    resume_stage = STAGE_ORDER[idx + 1]
                    break

    if not resume_stage:
        # Fall back to starting from the beginning
        resume_stage = PipelineStage.INTAKE

    # Extract saved context from partial results if available
    resume_context = None
    if last_run.result and isinstance(last_run.result, dict):
        resume_context = last_run.result.get("_resume_context")

    # Create a new pipeline run record for the retry
    run_id = uuid.uuid4()
    pipeline_run = PipelineRun(
        id=str(run_id),
        project_id=str(proj_uuid),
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
        "[Pipeline] Retrying pipeline for project %s from stage %s (new run %s, previous run %s)",
        project_id, resume_stage.value, run_id, last_run.id,
    )

    # Capture values for background task
    file_path = project.source_file_path
    brief = dict(project.writing_brief or {})
    run_id_str = str(run_id)

    async def _run_retry_pipeline():
        """Background task that retries the pipeline from the failed stage."""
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
                run_result = await bg_db.execute(
                    select(PipelineRun).where(PipelineRun.id == run_id_str)
                )
                run_record = run_result.scalar_one_or_none()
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
                    select(Project).where(Project.id == str(proj_uuid))
                )
                proj_record = proj_result.scalar_one_or_none()
                if proj_record:
                    proj_record.status = "completed" if final_state.current_stage == PipelineStage.COMPLETE else "failed"

                await bg_db.commit()

            except Exception as exc:
                logger.exception("[Pipeline] Retry pipeline run %s failed", run_id_str)

                run_result = await bg_db.execute(
                    select(PipelineRun).where(PipelineRun.id == run_id_str)
                )
                run_record = run_result.scalar_one_or_none()
                if run_record:
                    run_record.status = "failed"
                    run_record.error_message = str(exc)
                    run_record.completed_at = datetime.now(timezone.utc)

                proj_result = await bg_db.execute(
                    select(Project).where(Project.id == str(proj_uuid))
                )
                proj_record = proj_result.scalar_one_or_none()
                if proj_record:
                    proj_record.status = "failed"

                await bg_db.commit()

                await event_bus.emit_error(
                    project_id=project_id,
                    message=str(exc),
                )

    background_tasks.add_task(_run_retry_pipeline)

    return {
        "status": 202,
        "message": f"Pipeline retry started from stage '{resume_stage.value}'",
        "data": {
            "run_id": str(run_id),
            "project_id": project_id,
            "status": "running",
            "resume_from_stage": resume_stage.value,
            "previous_run_id": str(last_run.id),
        },
    }


@router.get("/projects/{project_id}/pipeline/status")
async def get_pipeline_status(
    project_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Get the current pipeline status for a project.

    Returns the PipelineState: stage, stages_completed, stages_remaining,
    progress_percent, error, and result summary.
    """
    # Validate project_id format
    try:
        proj_uuid = uuid.UUID(project_id)
    except ValueError:
        return {
            "status": 400,
            "message": f"Invalid project_id format: {project_id}",
            "data": None,
        }

    # Get the most recent pipeline run
    result = await db.execute(
        select(PipelineRun)
        .where(PipelineRun.project_id == str(proj_uuid))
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

    # Compute stages_completed and stages_remaining from stages_log
    completed_stages = [entry["stage"] for entry in (run.stages_log or [])]
    all_stage_values = [s.value for s in STAGE_ORDER]
    remaining_stages = [s for s in all_stage_values if s not in completed_stages]

    return {
        "status": 200,
        "message": "Pipeline status retrieved",
        "data": {
            "run_id": str(run.id),
            "project_id": project_id,
            "status": run.status,
            "current_stage": run.current_stage,
            "stages_completed": completed_stages,
            "stages_remaining": remaining_stages,
            "progress_percent": run.progress_percent,
            "started_at": run.started_at.isoformat() if run.started_at else None,
            "completed_at": run.completed_at.isoformat() if run.completed_at else None,
            "error": run.error_message,
            "stages_log": run.stages_log or [],
        },
    }


@router.get("/projects/{project_id}/pipeline/result")
async def get_pipeline_result(
    project_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Get the final pipeline result for a project.

    Returns the complete document and metadata when the pipeline
    has finished successfully. For failed pipelines with partial results,
    returns whatever was produced with a "partial": true flag.
    Returns 404 if no run exists.
    """
    # Validate project_id format
    try:
        proj_uuid = uuid.UUID(project_id)
    except ValueError:
        return {
            "status": 400,
            "message": f"Invalid project_id format: {project_id}",
            "data": None,
        }

    # Get the most recent pipeline run
    result = await db.execute(
        select(PipelineRun)
        .where(PipelineRun.project_id == str(proj_uuid))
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

    # If completed, return full result
    if run.status == "completed":
        return {
            "status": 200,
            "message": "Pipeline result retrieved",
            "data": {
                "run_id": str(run.id),
                "project_id": project_id,
                "status": "completed",
                "partial": False,
                "final_document": run.final_document,
                "result": run.result,
                "review_flags": run.review_flags,
                "stages_log": run.stages_log or [],
                "started_at": run.started_at.isoformat() if run.started_at else None,
                "completed_at": run.completed_at.isoformat() if run.completed_at else None,
            },
        }

    # If failed/cancelled but has partial results, return them
    if run.status in ("failed", "cancelled") and run.result:
        # Strip internal resume context from the response
        partial_result = dict(run.result)
        partial_result.pop("_resume_context", None)

        return {
            "status": 200,
            "message": f"Pipeline {run.status} with partial results",
            "data": {
                "run_id": str(run.id),
                "project_id": project_id,
                "status": run.status,
                "partial": True,
                "result": partial_result,
                "error": run.error_message,
                "current_stage": run.current_stage,
                "progress_percent": run.progress_percent,
                "stages_log": run.stages_log or [],
                "started_at": run.started_at.isoformat() if run.started_at else None,
                "completed_at": run.completed_at.isoformat() if run.completed_at else None,
            },
        }

    # Not completed and no partial results
    return {
        "status": 409,
        "message": f"Pipeline run is not complete. Current status: {run.status}",
        "data": {
            "run_id": str(run.id),
            "status": run.status,
            "current_stage": run.current_stage,
            "progress_percent": run.progress_percent,
            "error": run.error_message,
        },
    }
