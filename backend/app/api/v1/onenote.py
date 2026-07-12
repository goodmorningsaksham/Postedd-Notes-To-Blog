"""OneNote browsing and import endpoints."""

import json
import logging
import uuid
from datetime import datetime, timezone, timedelta

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.models.database import get_db
from app.models.project import Project
from app.models.user_connection import UserConnection
from app.schemas.onenote import ImportPageRequest, ImportPageResponse
from app.services.microsoft.graph_client import GraphClient, TokenExpiredError
from app.services.microsoft.oauth import MicrosoftOAuthService, OAuthError
from app.services.microsoft.onenote_service import OneNoteService
from app.storage.local import LocalStorage

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/onenote", tags=["OneNote"])


# ------------------------------------------------------------------
# DEPENDENCY: Authenticated Graph client
# ------------------------------------------------------------------


async def _get_graph_client(
    user_id: str,
    db: AsyncSession,
) -> GraphClient:
    """Resolve a valid GraphClient for the given user.

    Checks the stored UserConnection, refreshes the token if expired,
    and returns a ready-to-use GraphClient instance.

    Raises:
        ValueError: If no Microsoft connection exists or tokens are invalid.
    """
    stmt = select(UserConnection).where(
        UserConnection.user_id == user_id,
        UserConnection.provider == "microsoft",
    )
    result = await db.execute(stmt)
    connection = result.scalar_one_or_none()

    if not connection:
        raise ValueError("No Microsoft connection found. Please connect your account first.")

    # Check if token is expired and refresh if possible
    if connection.expires_at and datetime.now(timezone.utc) >= connection.expires_at:
        if not connection.refresh_token:
            raise ValueError("Access token expired and no refresh token available. Please reconnect.")

        try:
            oauth_service = MicrosoftOAuthService()
            token_response = await oauth_service.refresh_access_token(connection.refresh_token)
            connection.access_token = token_response.access_token
            connection.refresh_token = token_response.refresh_token or connection.refresh_token
            connection.expires_at = datetime.now(timezone.utc) + timedelta(
                seconds=token_response.expires_in
            )
            connection.scopes = token_response.scope
            await db.commit()
            logger.info("[OneNote] Refreshed token for user: %s", user_id)
        except OAuthError as e:
            raise ValueError(f"Token refresh failed: {e.message}. Please reconnect your account.")

    return GraphClient(connection.access_token)


# ------------------------------------------------------------------
# ENDPOINTS
# ------------------------------------------------------------------


@router.get("/notebooks")
async def list_notebooks(
    user_id: str = Query(default="anonymous", description="Local user identifier"),
    db: AsyncSession = Depends(get_db),
):
    """List all OneNote notebooks accessible to the user.

    Requires a valid Microsoft connection (OAuth tokens stored).
    """
    try:
        graph_client = await _get_graph_client(user_id, db)
    except ValueError as e:
        return {"status": 401, "message": str(e), "data": None}

    try:
        async with graph_client:
            service = OneNoteService(graph_client)
            notebooks = await service.list_notebooks()
    except TokenExpiredError:
        return {
            "status": 401,
            "message": "Microsoft token expired. Please reconnect your account.",
            "data": None,
        }
    except Exception as e:
        logger.exception("[OneNote] Failed to list notebooks for user %s", user_id)
        return {"status": 500, "message": f"Failed to list notebooks: {e}", "data": None}

    return {
        "status": 200,
        "message": "Notebooks retrieved",
        "data": {
            "notebooks": [nb.model_dump() for nb in notebooks],
            "count": len(notebooks),
        },
    }


@router.get("/notebooks/{notebook_id}/sections")
async def list_sections(
    notebook_id: str,
    user_id: str = Query(default="anonymous", description="Local user identifier"),
    db: AsyncSession = Depends(get_db),
):
    """List all sections in a OneNote notebook.

    Requires a valid Microsoft connection.
    """
    try:
        graph_client = await _get_graph_client(user_id, db)
    except ValueError as e:
        return {"status": 401, "message": str(e), "data": None}

    try:
        async with graph_client:
            service = OneNoteService(graph_client)
            sections = await service.list_sections(notebook_id)
    except TokenExpiredError:
        return {
            "status": 401,
            "message": "Microsoft token expired. Please reconnect your account.",
            "data": None,
        }
    except Exception as e:
        logger.exception(
            "[OneNote] Failed to list sections for notebook %s", notebook_id
        )
        return {"status": 500, "message": f"Failed to list sections: {e}", "data": None}

    return {
        "status": 200,
        "message": "Sections retrieved",
        "data": {
            "sections": [sec.model_dump() for sec in sections],
            "count": len(sections),
            "notebook_id": notebook_id,
        },
    }


@router.get("/sections/{section_id}/pages")
async def list_pages(
    section_id: str,
    user_id: str = Query(default="anonymous", description="Local user identifier"),
    db: AsyncSession = Depends(get_db),
):
    """List all pages in a OneNote section.

    Requires a valid Microsoft connection.
    """
    try:
        graph_client = await _get_graph_client(user_id, db)
    except ValueError as e:
        return {"status": 401, "message": str(e), "data": None}

    try:
        async with graph_client:
            service = OneNoteService(graph_client)
            pages = await service.list_pages(section_id)
    except TokenExpiredError:
        return {
            "status": 401,
            "message": "Microsoft token expired. Please reconnect your account.",
            "data": None,
        }
    except Exception as e:
        logger.exception("[OneNote] Failed to list pages for section %s", section_id)
        return {"status": 500, "message": f"Failed to list pages: {e}", "data": None}

    return {
        "status": 200,
        "message": "Pages retrieved",
        "data": {
            "pages": [pg.model_dump() for pg in pages],
            "count": len(pages),
            "section_id": section_id,
        },
    }


@router.post("/pages/{page_id}/import", status_code=201)
async def import_page(
    page_id: str,
    request: ImportPageRequest,
    db: AsyncSession = Depends(get_db),
):
    """Import a OneNote page into the processing pipeline.

    Steps:
    1. Fetch page content via Graph API
    2. Parse HTML into content blocks
    3. Download embedded images
    4. Create a Project record (source_type="onenote", source_id=page_id)
    5. Save parsed content as a JSON file in storage
    6. Return project_id (ready for questionnaire -> pipeline)
    """
    user_id = request.user_id

    try:
        graph_client = await _get_graph_client(user_id, db)
    except ValueError as e:
        return {"status": 401, "message": str(e), "data": None}

    try:
        async with graph_client:
            service = OneNoteService(graph_client)

            # 1. Fetch and parse page content
            page_content = await service.fetch_page_content(page_id)

            # 2. Generate project ID
            project_id = uuid.uuid4()
            project_id_str = str(project_id)

            # 3. Download embedded images to project storage
            image_storage_path = f"{settings.STORAGE_PATH}/{project_id_str}/images"
            local_image_paths: list[str] = []
            if page_content.images or page_content.ink_drawings:
                local_image_paths = await service.download_page_images(
                    page_content, image_storage_path
                )

            # 4. Prepare content blocks as serializable dicts
            content_blocks_data = [
                block.model_dump() for block in page_content.content_blocks
            ]

            # 5. Save parsed content as JSON to storage
            storage = LocalStorage()
            content_json = json.dumps(
                {
                    "source_type": "onenote",
                    "source_id": page_id,
                    "title": page_content.title,
                    "content_blocks": content_blocks_data,
                    "images": [img.model_dump() for img in page_content.images],
                    "ink_drawings": [ink.model_dump() for ink in page_content.ink_drawings],
                    "local_image_paths": local_image_paths,
                },
                indent=2,
            )
            content_path = f"{project_id_str}/onenote_content.json"
            stored_path = await storage.save_file(
                content=content_json.encode("utf-8"),
                filename=content_path,
            )

            # 6. Create Project record
            project_name = request.project_name or page_content.title or "OneNote Import"
            project = Project(
                id=project_id,
                name=project_name,
                status="created",
                source_file_path=stored_path,
                source_type="onenote",
                source_id=page_id,
                onenote_metadata={
                    "page_title": page_content.title,
                    "page_id": page_id,
                    "block_count": len(content_blocks_data),
                    "image_count": len(local_image_paths),
                },
                writing_brief=json.dumps({
                    "source_type": "onenote",
                    "source_id": page_id,
                    "page_title": page_content.title,
                }),
                created_at=datetime.now(timezone.utc),
                updated_at=datetime.now(timezone.utc),
            )
            db.add(project)
            await db.commit()
            await db.refresh(project)

    except TokenExpiredError:
        return {
            "status": 401,
            "message": "Microsoft token expired. Please reconnect your account.",
            "data": None,
        }
    except Exception as e:
        logger.exception("[OneNote] Failed to import page %s for user %s", page_id, user_id)
        return {"status": 500, "message": f"Import failed: {e}", "data": None}

    logger.info(
        "[OneNote] Imported page %s as project %s (%d blocks, %d images)",
        page_id,
        project_id_str,
        len(page_content.content_blocks),
        len(local_image_paths),
    )

    response_data = ImportPageResponse(
        project_id=project_id_str,
        page_id=page_id,
        title=page_content.title,
        block_count=len(page_content.content_blocks),
        image_count=len(local_image_paths),
        source_type="onenote",
    )

    return {
        "status": 201,
        "message": "OneNote page imported successfully",
        "data": response_data.model_dump(),
    }
