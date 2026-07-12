"""Project listing, detail, and deletion endpoints."""

import logging
import shutil
import uuid
from pathlib import Path

from fastapi import APIRouter, Depends
from sqlalchemy import select, delete, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.models.database import get_db
from app.models.project import Project
from app.models.pipeline_run import PipelineRun

logger = logging.getLogger(__name__)

router = APIRouter()


@router.get("/projects", status_code=200)
async def list_projects(
    db: AsyncSession = Depends(get_db),
):
    """List all projects with status, creation date, source info.

    Returns projects sorted by created_at descending (newest first).
    Includes pipeline progress for any currently-running pipelines.
    """
    result = await db.execute(
        select(Project).order_by(Project.created_at.desc())
    )
    projects = result.scalars().all()

    project_list = []
    for project in projects:
        # Get the latest pipeline run for progress info
        run_result = await db.execute(
            select(PipelineRun)
            .where(PipelineRun.project_id == project.id)
            .order_by(PipelineRun.started_at.desc())
            .limit(1)
        )
        latest_run = run_result.scalar_one_or_none()

        pipeline_progress = None
        if latest_run:
            pipeline_progress = {
                "run_id": str(latest_run.id),
                "status": latest_run.status,
                "current_stage": latest_run.current_stage,
                "progress_percent": latest_run.progress_percent,
            }

        project_list.append({
            "project_id": str(project.id),
            "name": project.name,
            "status": project.status,
            "source_type": project.source_type,
            "created_at": project.created_at.isoformat() if project.created_at else None,
            "updated_at": project.updated_at.isoformat() if project.updated_at else None,
            "pipeline_progress": pipeline_progress,
        })

    return {
        "status": 200,
        "message": "Projects retrieved",
        "data": {
            "projects": project_list,
            "count": len(project_list),
        },
    }


@router.get("/projects/{project_id}", status_code=200)
async def get_project(
    project_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Get a single project's full details including latest pipeline run status.

    Args:
        project_id: UUID of the project.

    Returns:
        200 with full project info and latest pipeline run status.
    """
    try:
        proj_uuid = uuid.UUID(project_id)
    except ValueError:
        return {
            "status": 400,
            "message": f"Invalid project_id format: {project_id}",
            "data": None,
        }

    result = await db.execute(select(Project).where(Project.id == str(proj_uuid)))
    project = result.scalar_one_or_none()

    if not project:
        return {
            "status": 404,
            "message": f"Project {project_id} not found",
            "data": None,
        }

    # Get the latest pipeline run
    run_result = await db.execute(
        select(PipelineRun)
        .where(PipelineRun.project_id == str(proj_uuid))
        .order_by(PipelineRun.started_at.desc())
        .limit(1)
    )
    latest_run = run_result.scalar_one_or_none()

    pipeline_info = None
    if latest_run:
        pipeline_info = {
            "run_id": str(latest_run.id),
            "status": latest_run.status,
            "current_stage": latest_run.current_stage,
            "progress_percent": latest_run.progress_percent,
            "started_at": latest_run.started_at.isoformat() if latest_run.started_at else None,
            "completed_at": latest_run.completed_at.isoformat() if latest_run.completed_at else None,
            "error_message": latest_run.error_message,
        }

    return {
        "status": 200,
        "message": "Project retrieved",
        "data": {
            "project_id": str(project.id),
            "name": project.name,
            "status": project.status,
            "source_type": project.source_type,
            "source_file_path": project.source_file_path,
            "writing_brief": project.writing_brief,
            "created_at": project.created_at.isoformat() if project.created_at else None,
            "updated_at": project.updated_at.isoformat() if project.updated_at else None,
            "onenote_metadata": project.onenote_metadata,
            "latest_pipeline_run": pipeline_info,
        },
    }


@router.delete("/projects/{project_id}", status_code=204)
async def delete_project(
    project_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Delete a project, all its pipeline runs, and storage files.

    Args:
        project_id: UUID of the project to delete.

    Returns:
        204 No Content on success.
    """
    try:
        proj_uuid = uuid.UUID(project_id)
    except ValueError:
        return {
            "status": 400,
            "message": f"Invalid project_id format: {project_id}",
            "data": None,
        }

    result = await db.execute(select(Project).where(Project.id == str(proj_uuid)))
    project = result.scalar_one_or_none()

    if not project:
        return {
            "status": 404,
            "message": f"Project {project_id} not found",
            "data": None,
        }

    # Delete all pipeline runs for this project
    await db.execute(
        delete(PipelineRun).where(PipelineRun.project_id == str(proj_uuid))
    )

    # Delete the project record
    await db.delete(project)
    await db.commit()

    # Delete storage files (project directory)
    storage_dir = Path(settings.STORAGE_PATH) / project_id
    if storage_dir.exists():
        try:
            shutil.rmtree(storage_dir)
            logger.info("[Projects] Deleted storage for project %s", project_id)
        except Exception as exc:
            logger.warning(
                "[Projects] Failed to delete storage for project %s: %s",
                project_id, exc,
            )

    logger.info("[Projects] Deleted project %s", project_id)

    # Return None for 204 No Content (FastAPI handles this)
    return None
