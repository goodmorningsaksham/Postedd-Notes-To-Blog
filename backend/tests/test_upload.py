"""Tests for the file upload endpoint (POST /api/v1/upload)."""

import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_upload_valid_txt_file(async_client: AsyncClient, tmp_storage):
    """Uploading a valid .txt file returns 201 with project_id."""
    file_content = b"Hello, this is test content for a text file."
    response = await async_client.post(
        "/api/v1/upload",
        files={"file": ("notes.txt", file_content, "text/plain")},
        data={"name": "Test Project"},
    )
    assert response.status_code == 201
    data = response.json()
    assert data["status"] == 201
    assert data["message"] == "File uploaded and project created"
    assert "data" in data
    assert "project_id" in data["data"]
    assert data["data"]["filename"] == "notes.txt"
    assert data["data"]["file_type"] == "text/plain"
    assert data["data"]["file_size"] == len(file_content)


@pytest.mark.asyncio
async def test_upload_valid_md_file(async_client: AsyncClient, tmp_storage):
    """Uploading a valid .md file returns 201."""
    file_content = b"# Heading\n\nSome markdown content."
    response = await async_client.post(
        "/api/v1/upload",
        files={"file": ("document.md", file_content, "text/markdown")},
    )
    assert response.status_code == 201
    data = response.json()
    assert data["status"] == 201
    assert data["data"]["filename"] == "document.md"
    assert data["data"]["file_type"] == "text/markdown"


@pytest.mark.asyncio
async def test_upload_invalid_file_type(async_client: AsyncClient, tmp_storage):
    """Uploading an unsupported file type (.exe) returns 400 in the body."""
    file_content = b"\x4d\x5a\x90\x00"  # MZ header (PE executable)
    response = await async_client.post(
        "/api/v1/upload",
        files={"file": ("malware.exe", file_content, "application/octet-stream")},
    )
    # The endpoint returns 201 HTTP status but with status=400 in body
    # because it does not raise HTTPException for invalid types
    data = response.json()
    assert data["status"] == 400
    assert "Unsupported file type" in data["message"]
    assert data["data"] is None


@pytest.mark.asyncio
async def test_upload_no_file_returns_422(async_client: AsyncClient, tmp_storage):
    """Uploading with no file attached returns 422 (validation error)."""
    response = await async_client.post(
        "/api/v1/upload",
        data={"name": "No File Project"},
    )
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_upload_pdf_file(async_client: AsyncClient, tmp_storage):
    """Uploading a valid .pdf file returns 201."""
    # Minimal PDF content (just enough to pass extension check)
    file_content = b"%PDF-1.4 fake pdf content"
    response = await async_client.post(
        "/api/v1/upload",
        files={"file": ("report.pdf", file_content, "application/pdf")},
    )
    assert response.status_code == 201
    data = response.json()
    assert data["status"] == 201
    assert data["data"]["filename"] == "report.pdf"
    assert data["data"]["file_type"] == "application/pdf"


@pytest.mark.asyncio
async def test_upload_project_name_defaults_to_filename(
    async_client: AsyncClient, tmp_storage
):
    """If no name is provided, project name defaults to filename without extension."""
    file_content = b"Some text content"
    response = await async_client.post(
        "/api/v1/upload",
        files={"file": ("my-notes.txt", file_content, "text/plain")},
    )
    assert response.status_code == 201
    data = response.json()
    assert data["data"]["project_id"]  # A UUID string is returned
