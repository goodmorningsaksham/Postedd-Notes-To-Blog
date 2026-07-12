"""Tests for the health check endpoint."""

import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_health_returns_200(async_client: AsyncClient):
    """GET /health returns 200 with status ok."""
    response = await async_client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert data["version"] == "0.1.0"
    assert "services" in data
    assert "database" in data["services"]
    assert "redis" in data["services"]


@pytest.mark.asyncio
async def test_health_database_connected(async_client: AsyncClient):
    """GET /health reports database as connected (uses SQLite in tests)."""
    response = await async_client.get("/health")
    data = response.json()
    assert data["services"]["database"] == "connected"


@pytest.mark.asyncio
async def test_health_response_structure(async_client: AsyncClient):
    """GET /health returns all expected top-level keys."""
    response = await async_client.get("/health")
    data = response.json()
    assert "status" in data
    assert "version" in data
    assert "services" in data
