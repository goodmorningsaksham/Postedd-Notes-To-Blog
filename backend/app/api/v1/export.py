"""Export endpoints — download project output as markdown, HTML, or PDF."""

import logging
import uuid

from fastapi import APIRouter, Depends
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.database import get_db
from app.models.project import Project
from app.models.pipeline_run import PipelineRun

logger = logging.getLogger(__name__)

router = APIRouter()


async def _get_completed_run(
    project_id: str, db: AsyncSession
) -> tuple:
    """Validate project and get its completed pipeline run.

    Returns:
        (project, pipeline_run, error_response) — error_response is None on success.
    """
    try:
        proj_uuid = uuid.UUID(project_id)
    except ValueError:
        return None, None, {
            "status": 400,
            "message": f"Invalid project_id format: {project_id}",
            "data": None,
        }

    result = await db.execute(select(Project).where(Project.id == str(proj_uuid)))
    project = result.scalar_one_or_none()

    if not project:
        return None, None, {
            "status": 404,
            "message": f"Project {project_id} not found",
            "data": None,
        }

    # Get the latest completed pipeline run
    run_result = await db.execute(
        select(PipelineRun)
        .where(PipelineRun.project_id == str(proj_uuid))
        .where(PipelineRun.status == "completed")
        .order_by(PipelineRun.started_at.desc())
        .limit(1)
    )
    run = run_result.scalar_one_or_none()

    if not run:
        return project, None, {
            "status": 409,
            "message": "No completed pipeline run for this project. Cannot export.",
            "data": None,
        }

    return project, run, None


def _extract_markdown(run: PipelineRun) -> str:
    """Extract markdown content from a completed pipeline run."""
    # The formatter agent stores final_markdown in the result dict
    result = run.result or {}
    markdown = result.get("final_markdown", "")

    # Fallback: use final_document if final_markdown is not available
    if not markdown:
        markdown = run.final_document or ""

    return markdown


def _extract_html(run: PipelineRun) -> str:
    """Extract HTML content from a completed pipeline run."""
    result = run.result or {}
    html = result.get("final_html", "")

    # Fallback: wrap markdown in a basic HTML document
    if not html:
        markdown_content = _extract_markdown(run)
        title = result.get("title", result.get("metadata", {}).get("title", "Postedd Export"))
        html = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{title}</title>
    <style>
        body {{
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
            line-height: 1.6;
            max-width: 800px;
            margin: 0 auto;
            padding: 2rem;
            color: #1a1a1a;
        }}
        h1 {{ font-size: 2rem; margin-bottom: 0.5rem; }}
        h2 {{ font-size: 1.5rem; margin-top: 2rem; }}
        h3 {{ font-size: 1.25rem; margin-top: 1.5rem; }}
        code {{ background: #f4f4f5; padding: 0.2em 0.4em; border-radius: 3px; font-size: 0.9em; }}
        pre {{ background: #f4f4f5; padding: 1rem; border-radius: 6px; overflow-x: auto; }}
        pre code {{ background: none; padding: 0; }}
        blockquote {{ border-left: 3px solid #3D7DFF; margin: 1rem 0; padding: 0.5rem 1rem; background: #f0f7ff; }}
        img {{ max-width: 100%; height: auto; }}
        hr {{ border: none; border-top: 1px solid #e5e5e5; margin: 2rem 0; }}
    </style>
</head>
<body>
<pre style="white-space: pre-wrap; font-family: inherit;">
{markdown_content}
</pre>
</body>
</html>"""

    return html


def _sanitize_filename(name: str) -> str:
    """Create a safe filename from a project name."""
    safe = "".join(c if c.isalnum() or c in ("-", "_", " ") else "" for c in name)
    safe = safe.strip().replace(" ", "-")
    return safe[:80] or "postedd-export"


@router.get("/projects/{project_id}/export/markdown")
async def export_markdown(
    project_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Download the project's final output as raw markdown.

    Returns:
        Markdown file as attachment.
    """
    project, run, error = await _get_completed_run(project_id, db)
    if error:
        return error

    markdown = _extract_markdown(run)

    if not markdown:
        return {
            "status": 409,
            "message": "Pipeline completed but no markdown content was produced.",
            "data": None,
        }

    filename = f"{_sanitize_filename(project.name)}.md"

    logger.info("[Export] Markdown export for project %s", project_id)

    return Response(
        content=markdown.encode("utf-8"),
        media_type="text/markdown",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
        },
    )


@router.get("/projects/{project_id}/export/html")
async def export_html(
    project_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Download the project's final output as standalone HTML.

    Returns:
        HTML file as attachment.
    """
    project, run, error = await _get_completed_run(project_id, db)
    if error:
        return error

    html = _extract_html(run)

    if not html:
        return {
            "status": 409,
            "message": "Pipeline completed but no HTML content was produced.",
            "data": None,
        }

    filename = f"{_sanitize_filename(project.name)}.html"

    logger.info("[Export] HTML export for project %s", project_id)

    return Response(
        content=html.encode("utf-8"),
        media_type="text/html",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
        },
    )


@router.get("/projects/{project_id}/export/pdf")
async def export_pdf(
    project_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Generate PDF export (future scope).

    Returns:
        501 Not Implemented with a clear message.
    """
    return Response(
        content='{"status": 501, "message": "PDF export is not yet implemented. Use markdown or HTML export for now.", "data": null}',
        status_code=501,
        media_type="application/json",
    )
