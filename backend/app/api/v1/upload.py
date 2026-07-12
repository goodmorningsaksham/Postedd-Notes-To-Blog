"""File upload endpoint."""

import logging
import time
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, UploadFile, File, Form, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.database import get_db
from app.models.project import Project
from app.storage.local import LocalStorage
from app.utils.file_processing import (
    validate_file_type,
    detect_file_type,
    get_file_extension,
    get_storage_path,
    ALLOWED_EXTENSIONS,
)

logger = logging.getLogger(__name__)

router = APIRouter()

# Maximum allowed file size: 50 MB
MAX_FILE_SIZE = 50 * 1024 * 1024


def _humanize_file_size(size_bytes: int) -> str:
    """Convert bytes to human-readable string (e.g., '2.4 MB')."""
    if size_bytes < 1024:
        return f"{size_bytes} B"
    elif size_bytes < 1024 * 1024:
        return f"{size_bytes / 1024:.1f} KB"
    elif size_bytes < 1024 * 1024 * 1024:
        return f"{size_bytes / (1024 * 1024):.1f} MB"
    else:
        return f"{size_bytes / (1024 * 1024 * 1024):.1f} GB"


@router.post("/upload", status_code=201)
async def upload_file(
    file: UploadFile = File(...),
    name: str = Form(default=""),
    db: AsyncSession = Depends(get_db),
):
    """Upload a source file and create a project.

    Accepts: PDF, PNG, JPG, JPEG, DOCX, TXT, MD files.
    Saves to storage/{project_id}/{filename}.
    Creates a Project record in the database.

    Returns:
        project_id, filename, file_type, file_size
    """
    upload_start = time.perf_counter()

    # Validate filename
    filename = file.filename or "unknown"
    if not validate_file_type(filename):
        ext = get_file_extension(filename)
        return {
            "status": 400,
            "message": f"Unsupported file type: '{ext}'. Allowed: {sorted(ALLOWED_EXTENSIONS)}",
            "data": None,
        }

    # Read file content
    content = await file.read()
    file_size = len(content)

    # --- File size validation ---
    if file_size == 0:
        return {
            "status": 400,
            "message": "Empty file uploaded.",
            "data": None,
        }

    if file_size > MAX_FILE_SIZE:
        return {
            "status": 413,
            "message": f"File too large. Maximum size: 50MB. Received: {file_size / (1024 * 1024):.1f}MB.",
            "data": None,
        }

    # Detect file type
    file_type = detect_file_type(filename) or file.content_type or "application/octet-stream"

    # Generate project ID and build storage path
    project_id = uuid.uuid4()
    storage_relative_path = get_storage_path(str(project_id), filename)

    # Save file to storage
    storage = LocalStorage()
    stored_path = await storage.save_file(
        content=content,
        filename=storage_relative_path,
    )

    # Create project record
    project_name = name if name else filename.rsplit(".", 1)[0]
    project = Project(
        id=project_id,
        name=project_name,
        status="created",
        source_file_path=stored_path,
        writing_brief={},
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc),
    )
    db.add(project)
    await db.commit()
    await db.refresh(project)

    logger.info(
        "[Upload] Created project %s from file %s (%d bytes, type=%s)",
        project_id, filename, file_size, file_type,
    )

    upload_time_ms = round((time.perf_counter() - upload_start) * 1000, 1)

    return {
        "status": 201,
        "message": "File uploaded and project created",
        "data": {
            "project_id": str(project_id),
            "filename": filename,
            "file_type": file_type,
            "file_size": file_size,
            "file_size_human": _humanize_file_size(file_size),
            "upload_time_ms": upload_time_ms,
        },
    }
