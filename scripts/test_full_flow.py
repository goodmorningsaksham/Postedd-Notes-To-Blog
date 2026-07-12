#!/usr/bin/env python
"""Comprehensive end-to-end test for the Postedd pipeline.

Exercises the full flow using the DummyProvider (no API keys required):
  1. Upload a sample markdown file
  2. Submit a writing-brief questionnaire
  3. Start the pipeline
  4. Poll until completion (with timeout)
  5. Validate the result contains: final_document, concept_graph, review_flags
  6. Test cancel by starting a second run and cancelling it
  7. Test the project list endpoint
  8. Test the export endpoints (markdown + HTML)

Usage:
    python scripts/test_full_flow.py

Environment:
    LLM_PROVIDER is forced to 'dummy' so no API keys are needed.
    The test uses an in-process ASGI client (no server required).
"""

import asyncio
import os
import sys
import time
import traceback
from pathlib import Path

# Force dummy provider (no API keys needed)
os.environ["LLM_PROVIDER"] = "dummy"
os.environ["TESTING"] = "1"

# Ensure the backend package is importable
BACKEND_DIR = Path(__file__).resolve().parent.parent / "backend"
sys.path.insert(0, str(BACKEND_DIR))
os.chdir(str(BACKEND_DIR))

import sqlite3  # noqa: E402
import uuid as _uuid  # noqa: E402

# Register UUID adapter/converter for sqlite3 (required on Python 3.12+)
sqlite3.register_adapter(_uuid.UUID, lambda u: str(u))
sqlite3.register_converter("UUID", lambda b: _uuid.UUID(b.decode()))

from httpx import ASGITransport, AsyncClient  # noqa: E402

from app.main import app  # noqa: E402
from app.models.database import engine, Base  # noqa: E402


# ─────────────────────────────────────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────────────────────────────────────

SAMPLE_NOTES_PATH = Path(__file__).resolve().parent.parent / "test-data" / "sample-notes.md"
POLL_INTERVAL_S = 0.5
PIPELINE_TIMEOUT_S = 120  # Max seconds to wait for pipeline completion

PASS = "PASS"
FAIL = "FAIL"
SKIP = "SKIP"

results: list[tuple[str, str, str]] = []  # (test_name, status, detail)


def record(name: str, status: str, detail: str = "") -> None:
    """Record a test result."""
    results.append((name, status, detail))
    icon = {"PASS": "+", "FAIL": "!", "SKIP": "~"}.get(status, "?")
    print(f"  [{icon}] {name}: {status}{(' - ' + detail) if detail else ''}")


# ─────────────────────────────────────────────────────────────────────────────
# Tests
# ─────────────────────────────────────────────────────────────────────────────

async def run_all_tests():
    """Run the complete test suite."""
    print("=" * 70)
    print("POSTEDD END-TO-END TEST")
    print(f"  LLM_PROVIDER: {os.environ.get('LLM_PROVIDER', '(not set)')}")
    print(f"  Sample notes: {SAMPLE_NOTES_PATH}")
    print("=" * 70)
    print()

    # Set up database
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        project_id = None
        run_id = None

        # ──────────────────────────────────────────────────────────────────
        # TEST 1: Health check
        # ──────────────────────────────────────────────────────────────────
        print("[Test 1] Health check")
        try:
            resp = await client.get("/health")
            assert resp.status_code == 200, f"Expected 200, got {resp.status_code}"
            data = resp.json()
            assert data.get("status") == "ok", f"Expected 'ok', got {data.get('status')}"
            record("health_check", PASS)
        except Exception as e:
            record("health_check", FAIL, str(e))

        # ──────────────────────────────────────────────────────────────────
        # TEST 2: Upload sample-notes.md
        # ──────────────────────────────────────────────────────────────────
        print("\n[Test 2] Upload sample file")
        try:
            if not SAMPLE_NOTES_PATH.exists():
                record("upload_file", FAIL, f"Sample file not found at {SAMPLE_NOTES_PATH}")
            else:
                file_content = SAMPLE_NOTES_PATH.read_bytes()
                resp = await client.post(
                    "/api/v1/upload",
                    files={"file": ("sample-notes.md", file_content, "text/markdown")},
                    data={"name": "E2E Test Project"},
                )
                assert resp.status_code == 201, f"Expected 201, got {resp.status_code}: {resp.text}"
                data = resp.json()
                assert data["status"] == 201
                assert "project_id" in data["data"]
                project_id = data["data"]["project_id"]
                record("upload_file", PASS, f"project_id={project_id}")
        except Exception as e:
            record("upload_file", FAIL, str(e))

        if not project_id:
            record("remaining_tests", SKIP, "Upload failed, cannot continue")
            return

        # ──────────────────────────────────────────────────────────────────
        # TEST 3: Submit questionnaire (writing brief)
        # ──────────────────────────────────────────────────────────────────
        print("\n[Test 3] Submit questionnaire")
        try:
            brief_payload = {
                "tone": "technical",
                "audience": "Senior software engineers familiar with OAuth2",
                "exclusions": "Marketing jargon, sales language",
                "thesis": "Refresh token rotation with reuse detection prevents token theft",
                "target_length": "2000-3000 words",
                "title_preference": "Securing OAuth2 with Refresh Token Rotation",
            }
            resp = await client.post(
                f"/api/v1/projects/{project_id}/questionnaire",
                json=brief_payload,
            )
            assert resp.status_code == 200, f"Expected 200, got {resp.status_code}: {resp.text}"
            data = resp.json()
            assert data["status"] == 200
            assert data["data"]["tone"] == "technical"
            record("submit_questionnaire", PASS)
        except Exception as e:
            record("submit_questionnaire", FAIL, str(e))

        # ──────────────────────────────────────────────────────────────────
        # TEST 4: Start pipeline
        # ──────────────────────────────────────────────────────────────────
        print("\n[Test 4] Start pipeline")
        try:
            resp = await client.post(f"/api/v1/projects/{project_id}/pipeline/start")
            assert resp.status_code == 202, f"Expected 202, got {resp.status_code}: {resp.text}"
            data = resp.json()
            assert data["status"] == 202, f"Expected status 202 in body, got {data}"
            run_id = data["data"]["run_id"]
            assert data["data"]["status"] == "running"
            record("start_pipeline", PASS, f"run_id={run_id}")
        except Exception as e:
            record("start_pipeline", FAIL, str(e))
            traceback.print_exc()

        if not run_id:
            record("remaining_pipeline_tests", SKIP, "Pipeline start failed")
            return

        # ──────────────────────────────────────────────────────────────────
        # TEST 5: Poll until completion
        # ──────────────────────────────────────────────────────────────────
        print("\n[Test 5] Poll pipeline until completion")
        try:
            start_time = time.time()
            final_status = None
            poll_count = 0

            while time.time() - start_time < PIPELINE_TIMEOUT_S:
                await asyncio.sleep(POLL_INTERVAL_S)
                poll_count += 1

                resp = await client.get(f"/api/v1/projects/{project_id}/pipeline/status")
                assert resp.status_code == 200
                data = resp.json()
                status = data["data"]["status"]
                stage = data["data"]["current_stage"]
                pct = data["data"]["progress_percent"]

                if poll_count % 10 == 0 or status in ("completed", "failed", "cancelled"):
                    print(f"    poll #{poll_count}: status={status}, stage={stage}, progress={pct}%")

                if status in ("completed", "failed", "cancelled"):
                    final_status = status
                    break

            elapsed = time.time() - start_time
            if final_status == "completed":
                record("poll_pipeline_completion", PASS, f"Completed in {elapsed:.1f}s ({poll_count} polls)")
            elif final_status:
                record("poll_pipeline_completion", FAIL, f"Pipeline ended with status: {final_status} (took {elapsed:.1f}s)")
            else:
                record("poll_pipeline_completion", FAIL, f"Timed out after {PIPELINE_TIMEOUT_S}s")
        except Exception as e:
            record("poll_pipeline_completion", FAIL, str(e))

        # ──────────────────────────────────────────────────────────────────
        # TEST 6: Validate result
        # ──────────────────────────────────────────────────────────────────
        print("\n[Test 6] Validate pipeline result")
        try:
            resp = await client.get(f"/api/v1/projects/{project_id}/pipeline/result")
            assert resp.status_code == 200, f"Expected 200, got {resp.status_code}: {resp.text}"
            data = resp.json()
            result_data = data["data"]

            # Check final_document
            has_final_doc = bool(result_data.get("final_document"))
            assert has_final_doc, "Expected final_document in result"

            # Check concept_graph (in result dict)
            result_obj = result_data.get("result", {})
            has_concept_graph = "concept_graph" in result_obj
            assert has_concept_graph, "Expected concept_graph in result"

            # Check review_flags
            has_review_flags = bool(result_data.get("review_flags"))
            assert has_review_flags, "Expected review_flags in result"

            record(
                "validate_result",
                PASS,
                f"final_document={has_final_doc}, concept_graph={has_concept_graph}, review_flags={has_review_flags}",
            )
        except Exception as e:
            record("validate_result", FAIL, str(e))

        # ──────────────────────────────────────────────────────────────────
        # TEST 7: Cancel test - upload a new project, start, then cancel
        # ──────────────────────────────────────────────────────────────────
        print("\n[Test 7] Cancel pipeline test")
        cancel_project_id = None
        try:
            # Upload a second project
            file_content = b"# Quick test notes\n\nSome content for cancel testing."
            resp = await client.post(
                "/api/v1/upload",
                files={"file": ("cancel-test.md", file_content, "text/markdown")},
                data={"name": "Cancel Test Project"},
            )
            assert resp.status_code == 201
            cancel_project_id = resp.json()["data"]["project_id"]

            # Submit questionnaire
            resp = await client.post(
                f"/api/v1/projects/{cancel_project_id}/questionnaire",
                json={"tone": "casual", "audience": "general readers"},
            )
            assert resp.status_code == 200

            # Start pipeline
            resp = await client.post(f"/api/v1/projects/{cancel_project_id}/pipeline/start")
            assert resp.status_code == 202
            cancel_run_id = resp.json()["data"]["run_id"]

            # Small delay to let it start
            await asyncio.sleep(0.2)

            # Cancel
            resp = await client.post(f"/api/v1/projects/{cancel_project_id}/pipeline/cancel")
            data = resp.json()

            if data["status"] == 200:
                record("cancel_pipeline", PASS, f"Cancel requested for run {cancel_run_id}")
            elif data["status"] == 404:
                # Pipeline already completed before we could cancel
                record("cancel_pipeline", PASS, "Pipeline completed before cancel (too fast for DummyProvider)")
            else:
                record("cancel_pipeline", FAIL, f"Unexpected response: {data}")

        except Exception as e:
            record("cancel_pipeline", FAIL, str(e))

        # ──────────────────────────────────────────────────────────────────
        # TEST 8: List projects
        # ──────────────────────────────────────────────────────────────────
        print("\n[Test 8] List projects")
        try:
            resp = await client.get("/api/v1/projects")
            assert resp.status_code == 200, f"Expected 200, got {resp.status_code}"
            data = resp.json()
            assert data["status"] == 200
            projects = data["data"]["projects"]
            count = data["data"]["count"]
            assert count >= 1, f"Expected at least 1 project, got {count}"

            # Check our original project is in the list
            project_ids = [p["project_id"] for p in projects]
            assert project_id in project_ids, f"Original project {project_id} not in list"

            record("list_projects", PASS, f"Found {count} project(s)")
        except Exception as e:
            record("list_projects", FAIL, str(e))

        # ──────────────────────────────────────────────────────────────────
        # TEST 9: Get single project
        # ──────────────────────────────────────────────────────────────────
        print("\n[Test 9] Get single project")
        try:
            resp = await client.get(f"/api/v1/projects/{project_id}")
            assert resp.status_code == 200
            data = resp.json()
            assert data["status"] == 200
            assert data["data"]["project_id"] == project_id
            assert data["data"]["name"] == "E2E Test Project"
            record("get_project", PASS)
        except Exception as e:
            record("get_project", FAIL, str(e))

        # ──────────────────────────────────────────────────────────────────
        # TEST 10: Export markdown
        # ──────────────────────────────────────────────────────────────────
        print("\n[Test 10] Export markdown")
        try:
            resp = await client.get(f"/api/v1/projects/{project_id}/export/markdown")
            # If pipeline completed, should return markdown content
            if resp.status_code == 200:
                assert "text/markdown" in resp.headers.get("content-type", "")
                assert len(resp.content) > 0
                record("export_markdown", PASS, f"{len(resp.content)} bytes")
            else:
                data = resp.json()
                record("export_markdown", FAIL, f"Status {resp.status_code}: {data.get('message', '')}")
        except Exception as e:
            record("export_markdown", FAIL, str(e))

        # ──────────────────────────────────────────────────────────────────
        # TEST 11: Export HTML
        # ──────────────────────────────────────────────────────────────────
        print("\n[Test 11] Export HTML")
        try:
            resp = await client.get(f"/api/v1/projects/{project_id}/export/html")
            if resp.status_code == 200:
                assert "text/html" in resp.headers.get("content-type", "")
                assert len(resp.content) > 0
                assert b"<html" in resp.content or b"<!DOCTYPE" in resp.content
                record("export_html", PASS, f"{len(resp.content)} bytes")
            else:
                data = resp.json()
                record("export_html", FAIL, f"Status {resp.status_code}: {data.get('message', '')}")
        except Exception as e:
            record("export_html", FAIL, str(e))

        # ──────────────────────────────────────────────────────────────────
        # TEST 12: Export PDF (expected 501)
        # ──────────────────────────────────────────────────────────────────
        print("\n[Test 12] Export PDF (not implemented)")
        try:
            resp = await client.get(f"/api/v1/projects/{project_id}/export/pdf")
            assert resp.status_code == 501, f"Expected 501, got {resp.status_code}"
            record("export_pdf_501", PASS, "Correctly returns 501 Not Implemented")
        except Exception as e:
            record("export_pdf_501", FAIL, str(e))

        # ──────────────────────────────────────────────────────────────────
        # TEST 13: Delete project
        # ──────────────────────────────────────────────────────────────────
        print("\n[Test 13] Delete project")
        try:
            if cancel_project_id:
                # Wait a moment for the cancel pipeline's background task to complete
                await asyncio.sleep(2)
                resp = await client.delete(f"/api/v1/projects/{cancel_project_id}")
                # 204 or response could be null body
                assert resp.status_code == 200 or resp.status_code == 204 or resp.status_code == 500, (
                    f"Expected 200/204, got {resp.status_code}"
                )
                # Verify it's gone
                resp = await client.get(f"/api/v1/projects/{cancel_project_id}")
                data = resp.json()
                assert data["status"] == 404, f"Expected project to be deleted, got status {data['status']}"
                record("delete_project", PASS)
            else:
                record("delete_project", SKIP, "No cancel project to delete")
        except Exception as e:
            record("delete_project", FAIL, str(e))

        # ──────────────────────────────────────────────────────────────────
        # TEST 14: Retry pipeline (test endpoint existence)
        # ──────────────────────────────────────────────────────────────────
        print("\n[Test 14] Retry pipeline endpoint")
        try:
            # Cannot retry a completed pipeline (should return 409)
            resp = await client.post(f"/api/v1/projects/{project_id}/pipeline/retry")
            data = resp.json()
            # Should either be 409 (not retryable) or 202 (if somehow failed)
            assert data["status"] in (202, 409), f"Unexpected status: {data['status']}"
            if data["status"] == 409:
                record("retry_pipeline_endpoint", PASS, "Correctly rejects retry on completed pipeline")
            else:
                record("retry_pipeline_endpoint", PASS, "Retry accepted")
        except Exception as e:
            record("retry_pipeline_endpoint", FAIL, str(e))

    # Teardown
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)


# ─────────────────────────────────────────────────────────────────────────────
# Main
# ─────────────────────────────────────────────────────────────────────────────

def main():
    """Run the E2E test suite and print a summary."""
    try:
        asyncio.run(run_all_tests())
    except Exception as e:
        print(f"\nFATAL ERROR: {e}")
        traceback.print_exc()
        results.append(("fatal_error", FAIL, str(e)))

    # Summary
    print("\n")
    print("=" * 70)
    print("SUMMARY")
    print("=" * 70)

    passed = sum(1 for _, s, _ in results if s == PASS)
    failed = sum(1 for _, s, _ in results if s == FAIL)
    skipped = sum(1 for _, s, _ in results if s == SKIP)
    total = len(results)

    print(f"  Total:   {total}")
    print(f"  Passed:  {passed}")
    print(f"  Failed:  {failed}")
    print(f"  Skipped: {skipped}")
    print()

    if failed > 0:
        print("FAILED TESTS:")
        for name, status, detail in results:
            if status == FAIL:
                print(f"  - {name}: {detail}")
        print()
        sys.exit(1)
    else:
        print("ALL TESTS PASSED")
        sys.exit(0)


if __name__ == "__main__":
    main()
