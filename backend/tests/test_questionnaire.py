"""Tests for the questionnaire endpoint (POST/GET /api/v1/projects/{id}/questionnaire)."""

import uuid

import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_submit_valid_brief(async_client: AsyncClient, tmp_storage):
    """Submitting a valid writing brief returns 200 with the stored brief."""
    # First, create a project via upload
    file_content = b"Test content for questionnaire test."
    upload_resp = await async_client.post(
        "/api/v1/upload",
        files={"file": ("test.txt", file_content, "text/plain")},
    )
    assert upload_resp.status_code == 201
    project_id = upload_resp.json()["data"]["project_id"]

    # Submit questionnaire
    brief_data = {
        "tone": "technical",
        "audience": "Software engineers with 5+ years experience",
        "exclusions": "Do not cover legacy systems",
        "thesis": "Microservices improve developer productivity",
        "target_length": "2000 words",
        "title_preference": "The Microservices Advantage",
    }
    response = await async_client.post(
        f"/api/v1/projects/{project_id}/questionnaire",
        json=brief_data,
    )
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == 200
    assert data["message"] == "Writing brief saved successfully"
    assert data["data"]["tone"] == "technical"
    assert data["data"]["audience"] == "Software engineers with 5+ years experience"
    assert data["data"]["thesis"] == "Microservices improve developer productivity"


@pytest.mark.asyncio
async def test_submit_missing_required_fields(async_client: AsyncClient):
    """Submitting with missing required fields (tone, audience) returns 422."""
    project_id = str(uuid.uuid4())

    # Missing both required fields
    response = await async_client.post(
        f"/api/v1/projects/{project_id}/questionnaire",
        json={},
    )
    assert response.status_code == 422

    # Missing audience
    response = await async_client.post(
        f"/api/v1/projects/{project_id}/questionnaire",
        json={"tone": "technical"},
    )
    assert response.status_code == 422

    # Missing tone
    response = await async_client.post(
        f"/api/v1/projects/{project_id}/questionnaire",
        json={"audience": "developers"},
    )
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_submit_for_nonexistent_project(async_client: AsyncClient):
    """Submitting a brief for a non-existent project returns 404 in body."""
    nonexistent_id = str(uuid.uuid4())
    brief_data = {
        "tone": "formal",
        "audience": "Executives",
    }
    response = await async_client.post(
        f"/api/v1/projects/{nonexistent_id}/questionnaire",
        json=brief_data,
    )
    # The endpoint returns HTTP 200 but with status=404 in body
    data = response.json()
    assert data["status"] == 404
    assert "not found" in data["message"]


@pytest.mark.asyncio
async def test_get_questionnaire_after_submit(async_client: AsyncClient, tmp_storage):
    """GET questionnaire returns the previously submitted brief."""
    # Create project
    upload_resp = await async_client.post(
        "/api/v1/upload",
        files={"file": ("test.txt", b"content", "text/plain")},
    )
    project_id = upload_resp.json()["data"]["project_id"]

    # Submit brief
    brief_data = {
        "tone": "conversational",
        "audience": "Beginners in cloud computing",
    }
    await async_client.post(
        f"/api/v1/projects/{project_id}/questionnaire",
        json=brief_data,
    )

    # Retrieve brief
    response = await async_client.get(
        f"/api/v1/projects/{project_id}/questionnaire",
    )
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == 200
    assert data["data"]["tone"] == "conversational"
    assert data["data"]["audience"] == "Beginners in cloud computing"


@pytest.mark.asyncio
async def test_submit_invalid_project_id_format(async_client: AsyncClient):
    """Submitting with an invalid UUID format returns 400 in body."""
    brief_data = {
        "tone": "formal",
        "audience": "Executives",
    }
    response = await async_client.post(
        "/api/v1/projects/not-a-uuid/questionnaire",
        json=brief_data,
    )
    data = response.json()
    assert data["status"] == 400
    assert "Invalid project_id format" in data["message"]
