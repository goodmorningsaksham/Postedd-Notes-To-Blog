"""Pytest configuration and shared fixtures for Postedd backend tests."""

import asyncio
import json
import os
import sqlite3
import tempfile
import uuid
from pathlib import Path
from typing import Any, AsyncGenerator

# Disable rate limiting in tests
os.environ["TESTING"] = "1"

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

# Register UUID adapter/converter for sqlite3 (required on Python 3.12+)
sqlite3.register_adapter(uuid.UUID, lambda u: str(u))
sqlite3.register_converter("UUID", lambda b: uuid.UUID(b.decode()))

from app.main import app
from app.models.database import engine, Base
from app.services.llm.base import LLMProvider
from tests.mocks.llm_responses import (
    CONTEXT_INTAKE_RESPONSE,
    INGESTION_RESPONSE,
    DIAGRAM_RECONSTRUCTION_RESPONSE,
    CONCEPT_GRAPH_RESPONSE,
    GAP_DETECTION_RESPONSE,
    DRAFTING_RESPONSE,
    TECHNICAL_REVIEW_APPROVED_RESPONSE,
    EDITORIAL_REVIEW_APPROVED_RESPONSE,
    FORMATTER_RESPONSE,
)


# ─────────────────────────────────────────────────────────────────────────────
# Event loop fixture
# ─────────────────────────────────────────────────────────────────────────────


@pytest.fixture(scope="session")
def event_loop():
    """Create a session-scoped event loop."""
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


# ─────────────────────────────────────────────────────────────────────────────
# MockLLMProvider
# ─────────────────────────────────────────────────────────────────────────────


class MockLLMProvider(LLMProvider):
    """Mock LLM provider that returns configurable predetermined responses.

    Usage:
        mock_llm = MockLLMProvider()
        mock_llm.set_structured_response({"key": "value"})
        result = await mock_llm.generate_structured(...)
        assert result == {"key": "value"}
    """

    def __init__(self):
        self._text_response: str = "Mock LLM response"
        self._structured_response: dict[str, Any] = {}
        self._vision_response: str = '{"text_content": "extracted text", "diagrams": [], "tables": []}'
        self._call_count: int = 0
        self._calls: list[dict[str, Any]] = []

    @property
    def call_count(self) -> int:
        """Number of times any generate method was called."""
        return self._call_count

    @property
    def calls(self) -> list[dict[str, Any]]:
        """Record of all calls made to generate methods."""
        return self._calls

    def set_text_response(self, response: str) -> None:
        """Set the response for generate() calls."""
        self._text_response = response

    def set_structured_response(self, response: dict[str, Any]) -> None:
        """Set the response for generate_structured() calls."""
        self._structured_response = response

    def set_vision_response(self, response: str) -> None:
        """Set the response for generate_with_vision() calls."""
        self._vision_response = response

    async def generate(
        self,
        system_prompt: str,
        user_message: str,
        max_tokens: int = 1500,
        temperature: float = 0.7,
    ) -> str:
        """Return predetermined text response."""
        self._call_count += 1
        self._calls.append({
            "method": "generate",
            "system_prompt": system_prompt,
            "user_message": user_message,
            "max_tokens": max_tokens,
            "temperature": temperature,
        })
        return self._text_response

    async def generate_with_vision(
        self,
        system_prompt: str,
        user_message: str,
        images: list[bytes],
        max_tokens: int = 2000,
    ) -> str:
        """Return predetermined vision response."""
        self._call_count += 1
        self._calls.append({
            "method": "generate_with_vision",
            "system_prompt": system_prompt,
            "user_message": user_message,
            "image_count": len(images),
            "max_tokens": max_tokens,
        })
        return self._vision_response

    async def generate_structured(
        self,
        system_prompt: str,
        user_message: str,
        schema: dict,
        max_tokens: int = 1500,
    ) -> dict:
        """Return predetermined structured response."""
        self._call_count += 1
        self._calls.append({
            "method": "generate_structured",
            "system_prompt": system_prompt,
            "user_message": user_message,
            "schema": schema,
            "max_tokens": max_tokens,
        })
        return self._structured_response


# ─────────────────────────────────────────────────────────────────────────────
# Fixtures
# ─────────────────────────────────────────────────────────────────────────────


@pytest.fixture
def mock_llm() -> MockLLMProvider:
    """Provide a fresh MockLLMProvider instance."""
    return MockLLMProvider()


@pytest_asyncio.fixture
async def async_client() -> AsyncGenerator[AsyncClient, None]:
    """Provide an async HTTP client for testing the FastAPI app."""
    # Set up database tables
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        yield client

    # Teardown: drop tables
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)


@pytest.fixture
def tmp_storage(tmp_path: Path) -> Path:
    """Provide a temporary storage directory for file tests.

    Overrides the STORAGE_PATH setting so uploads go to the tmp directory.
    """
    storage_dir = tmp_path / "storage"
    storage_dir.mkdir()

    # Patch the settings
    from app.config import settings
    original_path = settings.STORAGE_PATH
    settings.STORAGE_PATH = str(storage_dir)

    yield storage_dir

    # Restore
    settings.STORAGE_PATH = original_path


@pytest.fixture
def sample_context() -> dict[str, Any]:
    """Provide a realistic pipeline context dict for testing agents.

    Mimics the accumulated context that agents would receive mid-pipeline.
    """
    return {
        "project_id": "test-project-123",
        "file_path": "/tmp/test-notes.md",
        "filename": "test-notes.md",
        "file_type": "markdown",
        "source_type": "upload",
        "writing_brief": {
            "tone": "technical",
            "audience": "Senior software engineers",
            "exclusions": [],
            "thesis": "Microservices architecture improves scalability",
            "target_length": {"min_words": 1500, "max_words": 2500},
            "title_preference": "Building Scalable Systems with Microservices",
            "keywords": ["microservices", "scalability", "docker", "kubernetes"],
        },
        "raw_content": (
            "# Introduction to Microservices\n\n"
            "Microservices architecture is a design approach that structures "
            "an application as a collection of loosely coupled services.\n\n"
            "## Benefits\n\n"
            "- Independent deployment\n"
            "- Technology diversity\n"
            "- Fault isolation\n\n"
            "## Scaling Strategies\n\n"
            "Horizontal scaling allows individual services to be scaled "
            "independently based on their specific load requirements.\n\n"
            "```bash\ndocker-compose up -d --build\n```\n"
        ),
        "content_preview": (
            "# Introduction to Microservices\n\n"
            "Microservices architecture is a design approach..."
        ),
        "content_blocks": INGESTION_RESPONSE["content_blocks"],
        "diagrams": DIAGRAM_RECONSTRUCTION_RESPONSE["diagrams"],
        "concept_graph": CONCEPT_GRAPH_RESPONSE,
        "intake_metadata": {
            "content_domain": "software engineering",
            "audience_segment": "backend developers",
            "complexity_score": 4,
            "source_document_type": "technical_report",
            "inferred_defaults": [],
            "contradictions": [],
        },
        "gaps": GAP_DETECTION_RESPONSE["gaps"],
        "overall_readiness": 0.78,
        "draft_sections": DRAFTING_RESPONSE["draft_sections"],
        "draft_title": "Building Scalable Systems with Microservices",
        "draft_word_count": 1800,
        "technical_review": TECHNICAL_REVIEW_APPROVED_RESPONSE,
        "technical_verdict": "APPROVED",
        "editorial_review": EDITORIAL_REVIEW_APPROVED_RESPONSE,
        "editorial_verdict": "APPROVED",
    }


@pytest.fixture
def sample_markdown_content() -> str:
    """Return sample markdown content mimicking realistic source notes."""
    return (
        "# Introduction to Microservices\n\n"
        "Microservices architecture is a design approach that structures "
        "an application as a collection of loosely coupled services.\n\n"
        "## Benefits\n\n"
        "- Independent deployment\n"
        "- Technology diversity\n"
        "- Fault isolation\n"
        "- Team autonomy\n\n"
        "## Architecture Overview\n\n"
        "The system uses an API gateway pattern where all client requests "
        "are routed through a single entry point.\n\n"
        "```python\n"
        "from fastapi import FastAPI\n"
        "app = FastAPI()\n\n"
        "@app.get('/health')\n"
        "def health():\n"
        "    return {'status': 'ok'}\n"
        "```\n\n"
        "## Scaling Strategies\n\n"
        "Horizontal scaling allows individual services to be scaled "
        "independently based on their specific load requirements.\n\n"
        "> Note: Always set resource limits when scaling services.\n\n"
        "```bash\ndocker-compose up -d --build\nkubectl scale deployment user-service --replicas=5\n```\n"
    )
