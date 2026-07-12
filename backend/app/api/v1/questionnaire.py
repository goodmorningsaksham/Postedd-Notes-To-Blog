"""Context questionnaire endpoint for writing brief configuration."""

import logging
import uuid
from typing import Optional

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm.attributes import flag_modified

from app.models.database import get_db
from app.models.project import Project

logger = logging.getLogger(__name__)

router = APIRouter()


class WritingBriefRequest(BaseModel):
    """Request body for setting the writing brief / context questionnaire."""

    tone: str = Field(
        ...,
        min_length=1,
        max_length=200,
        description="Desired tone of the output (e.g., 'formal', 'conversational', 'technical')",
    )
    audience: str = Field(
        ...,
        min_length=1,
        max_length=500,
        description="Target audience for the document (e.g., 'software engineers', 'executives')",
    )
    exclusions: Optional[str] = Field(
        None,
        max_length=2000,
        description="Topics, terms, or sections to explicitly exclude",
    )
    thesis: Optional[str] = Field(
        None,
        max_length=2000,
        description="Central thesis or main argument the document should convey",
    )
    target_length: Optional[str] = Field(
        None,
        max_length=100,
        description="Desired output length (e.g., '2000 words', '5 pages', 'concise')",
    )
    title_preference: Optional[str] = Field(
        None,
        max_length=300,
        description="Preferred title or title style for the output document",
    )


class WritingBriefResponse(BaseModel):
    """Response body confirming the writing brief."""

    tone: str
    audience: str
    exclusions: Optional[str] = None
    thesis: Optional[str] = None
    target_length: Optional[str] = None
    title_preference: Optional[str] = None


@router.post("/projects/{project_id}/questionnaire", status_code=200)
async def submit_questionnaire(
    project_id: str,
    request: WritingBriefRequest,
    db: AsyncSession = Depends(get_db),
):
    """Submit the writing brief / context questionnaire for a project.

    This sets the creative parameters that guide the pipeline's output.

    Args:
        project_id: UUID of the project.
        request: The writing brief fields.

    Returns:
        200 with the validated and stored writing brief.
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

    result = await db.execute(select(Project).where(Project.id == str(proj_uuid)))
    project = result.scalar_one_or_none()

    if not project:
        return {
            "status": 404,
            "message": f"Project {project_id} not found",
            "data": None,
        }

    # Build the writing brief dict
    writing_brief = {
        "tone": request.tone,
        "audience": request.audience,
        "exclusions": request.exclusions,
        "thesis": request.thesis,
        "target_length": request.target_length,
        "title_preference": request.title_preference,
    }

    # Update project record
    project.writing_brief = writing_brief
    flag_modified(project, "writing_brief")
    await db.commit()
    await db.refresh(project)

    logger.info("[Questionnaire] Updated writing brief for project %s", project_id)

    return {
        "status": 200,
        "message": "Writing brief saved successfully",
        "data": writing_brief,
    }


@router.get("/projects/{project_id}/questionnaire", status_code=200)
async def get_questionnaire(
    project_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Retrieve the current writing brief for a project.

    Args:
        project_id: UUID of the project.

    Returns:
        200 with the writing brief, or 404 if project not found.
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

    return {
        "status": 200,
        "message": "Writing brief retrieved",
        "data": project.writing_brief or {},
    }
