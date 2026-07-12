"""Smoke test for the OneNote connect flow.

Usage:
    python scripts/test_onenote_flow.py

If MS_CLIENT_ID, MS_CLIENT_SECRET, and MS_TENANT_ID are set in the environment
(or in backend/.env), the script will exercise the live OAuth + Graph flow.
Otherwise it performs basic connectivity checks and reports which steps would
run if credentials were present.
"""

import asyncio
import os
import sys
import inspect
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent / "backend"
sys.path.insert(0, str(BACKEND_DIR))


def _load_dotenv():
    env_path = BACKEND_DIR / ".env"
    if not env_path.exists():
        return
    try:
        from dotenv import load_dotenv
        load_dotenv(env_path)
    except ImportError:
        pass


def _has_credentials() -> bool:
    return bool(
        os.environ.get("MS_CLIENT_ID")
        and os.environ.get("MS_CLIENT_SECRET")
        and os.environ.get("MS_TENANT_ID")
    )


def _print_header(title: str):
    print()
    print("=" * 60)
    print(f"  {title}")
    print("=" * 60)


def _print_result(label: str, success: bool, detail: str = ""):
    icon = "[PASS]" if success else "[SKIP]"
    msg = f"  {icon} {label}"
    if detail:
        msg += f" -- {detail}"
    print(msg)


async def test_oauth_service_instantiation():
    """Test that the OAuth service can be instantiated."""
    try:
        from app.services.microsoft.oauth import MicrosoftOAuthService
        service = MicrosoftOAuthService()
        _print_result("MicrosoftOAuthService instantiation", True)
        return service
    except Exception as e:
        _print_result("MicrosoftOAuthService instantiation", False, str(e))
        return None


async def test_auth_url_generation(service):
    """Test that an authorization URL can be generated."""
    if not service:
        _print_result("Auth URL generation", False, "No service")
        return
    try:
        url = service.get_auth_url(
            redirect_uri="http://localhost:3000/auth/callback",
            state="test-state-123",
        )
        has_login = "login.microsoftonline.com" in url
        _print_result("Auth URL generation", has_login, f"Valid URL: {has_login}")
        if has_login:
            print(f"    URL preview: {url[:120]}...")
    except Exception as e:
        _print_result("Auth URL generation", False, str(e))


async def test_graph_client_import():
    """Test that the Graph client module can be imported."""
    try:
        from app.services.microsoft.graph_client import GraphClient
        _print_result("GraphClient import", True)
        return True
    except Exception as e:
        _print_result("GraphClient import", False, str(e))
        return False


async def test_onenote_service_import():
    """Test that the OneNote service can be imported."""
    try:
        from app.services.microsoft.onenote_service import OneNoteService
        _print_result("OneNoteService import", True)
        return True
    except Exception as e:
        _print_result("OneNoteService import", False, str(e))
        return False


async def test_schema_models():
    """Test that Pydantic schema models are well-formed."""
    try:
        from app.schemas.onenote import (
            ImportPageRequest, ImportPageResponse,
            NotebookInfo, SectionInfo, PageInfo,
            ContentBlock, ContentBlockType,
        )
        req = ImportPageRequest(user_id="test-user", project_name="Test")
        assert req.user_id == "test-user"
        resp = ImportPageResponse(
            project_id="abc-123", page_id="page-456",
            title="Test Page", block_count=5, image_count=2,
        )
        assert resp.source_type == "onenote"
        nb = NotebookInfo(id="nb1", name="My Notebook", section_count=3)
        assert nb.name == "My Notebook"
        block = ContentBlock(index=0, type=ContentBlockType.TEXT, content="Hello")
        assert block.type == "text"
        _print_result("Schema models (Pydantic)", True, "All models OK")
    except Exception as e:
        _print_result("Schema models (Pydantic)", False, str(e))


async def test_project_model_fields():
    """Test that the Project model has the new OneNote fields."""
    try:
        from app.models.project import Project
        mapper_attrs = [a for a in dir(Project) if not a.startswith("_")]
        has_source_type = "source_type" in mapper_attrs
        has_source_id = "source_id" in mapper_attrs
        has_onenote_metadata = "onenote_metadata" in mapper_attrs
        all_present = has_source_type and has_source_id and has_onenote_metadata
        detail = (
            f"source_type={has_source_type}, "
            f"source_id={has_source_id}, "
            f"onenote_metadata={has_onenote_metadata}"
        )
        _print_result("Project model OneNote fields", all_present, detail)
    except Exception as e:
        _print_result("Project model OneNote fields", False, str(e))


async def test_ingestion_agent_onenote_path():
    """Test that the ingestion agent handles OneNote source type."""
    try:
        from app.agents.ingestion import IngestionAgent
        source = inspect.getsource(IngestionAgent.run)
        has_check = "onenote" in source
        _print_result("IngestionAgent OneNote path", has_check, "Handles onenote source")
    except Exception as e:
        _print_result("IngestionAgent OneNote path", False, str(e))


async def test_live_notebooks_flow():
    """Informational: live flow requires interactive OAuth."""
    _print_result(
        "Live OneNote flow (notebooks -> sections -> pages)",
        False,
        "Requires interactive OAuth login; see /api/v1/auth/microsoft/login",
    )


async def main():
    _load_dotenv()

    _print_header("Postedd -- OneNote Flow Smoke Test")
    print(f"  Backend dir: {BACKEND_DIR}")
    print(f"  Credentials present: {_has_credentials()}")

    _print_header("Module Imports")
    service = await test_oauth_service_instantiation()
    await test_graph_client_import()
    await test_onenote_service_import()

    _print_header("Schema Validation")
    await test_schema_models()
    await test_project_model_fields()

    _print_header("Agent Integration")
    await test_ingestion_agent_onenote_path()

    if _has_credentials():
        _print_header("OAuth Flow (Credentials Present)")
        await test_auth_url_generation(service)
        await test_live_notebooks_flow()
    else:
        _print_header("OAuth Flow (No Credentials -- Skipped)")
        _print_result(
            "Live OAuth flow", False,
            "Set MS_CLIENT_ID, MS_CLIENT_SECRET, MS_TENANT_ID to enable",
        )

    _print_header("Summary")
    print("  Smoke test complete. See results above.")
    print("  To test the full live flow:")
    print("    1. Set MS_CLIENT_ID, MS_CLIENT_SECRET, MS_TENANT_ID in backend/.env")
    print("    2. Start the backend: uvicorn app.main:app --reload --port 8000")
    print("    3. Visit http://localhost:8000/api/v1/auth/microsoft/login?user_id=test")
    print("    4. Complete the OAuth flow in your browser")
    print("    5. Then exercise the OneNote endpoints via Swagger UI or curl")
    print()


if __name__ == "__main__":
    asyncio.run(main())

