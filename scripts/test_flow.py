"""End-to-end test script for the Postedd backend pipeline.

Usage:
    cd backend
    python ../scripts/test_flow.py

Requires the backend to be running at http://localhost:8000.
"""

import sys
import time
import requests

BASE_URL = "http://localhost:8000"
POLL_INTERVAL = 3  # seconds
MAX_POLL_ATTEMPTS = 60  # 3 minutes max

SAMPLE_FILE = "../test-data/sample-notes.md"


def main():
    print("=" * 60)
    print("Postedd Backend - End-to-End Flow Test")
    print("=" * 60)
    print()

    # Step 0: Health check
    print("[1/5] Health check...")
    try:
        resp = requests.get(f"{BASE_URL}/health", timeout=5)
        resp.raise_for_status()
        print(f"  OK: {resp.json()}")
    except Exception as e:
        print(f"  FAIL: Backend not reachable at {BASE_URL}")
        print(f"  Error: {e}")
        print("\n  Make sure the backend is running: cd backend && uvicorn app.main:app --reload")
        sys.exit(1)

    # Step 1: Upload file
    print("\n[2/5] Uploading sample file...")
    try:
        with open(SAMPLE_FILE, "rb") as f:
            files = {"file": ("sample-notes.md", f, "text/markdown")}
            data = {"name": "Test OAuth2 Notes"}
            resp = requests.post(f"{BASE_URL}/api/v1/upload", files=files, data=data, timeout=30)
    except FileNotFoundError:
        print(f"  FAIL: Sample file not found at {SAMPLE_FILE}")
        print("  Make sure you run this from the project root or adjust the path.")
        sys.exit(1)

    upload_result = resp.json()
    print(f"  Response status: {resp.status_code}")
    print(f"  Body: {upload_result}")

    if upload_result.get("status") != 201:
        print(f"  FAIL: Expected status 201, got {upload_result.get('status')}")
        sys.exit(1)

    project_id = upload_result["data"]["project_id"]
    print(f"  Project ID: {project_id}")

    # Step 2: Submit questionnaire
    print("\n[3/5] Submitting writing brief (questionnaire)...")
    questionnaire = {
        "tone": "technical",
        "audience": "Senior backend engineers familiar with OAuth2",
        "exclusions": "Do not cover OAuth1 or SAML",
        "thesis": "Refresh token rotation is essential for security in long-lived sessions",
        "target_length": "2000 words",
        "title_preference": "Implementing Secure OAuth2 Refresh Token Rotation",
    }
    resp = requests.post(
        f"{BASE_URL}/api/v1/projects/{project_id}/questionnaire",
        json=questionnaire,
        timeout=10,
    )
    q_result = resp.json()
    print(f"  Response status: {resp.status_code}")
    print(f"  Body: {q_result}")

    if q_result.get("status") not in (200, 201):
        print(f"  FAIL: Expected status 200, got {q_result.get('status')}")
        sys.exit(1)

    # Step 3: Start pipeline
    print("\n[4/5] Starting pipeline...")
    resp = requests.post(
        f"{BASE_URL}/api/v1/projects/{project_id}/pipeline/start",
        timeout=10,
    )
    start_result = resp.json()
    print(f"  Response status: {resp.status_code}")
    print(f"  Body: {start_result}")

    if start_result.get("status") != 202:
        print(f"  FAIL: Expected status 202, got {start_result.get('status')}")
        sys.exit(1)

    run_id = start_result["data"].get("run_id")
    print(f"  Run ID: {run_id}")

    # Step 4: Poll until complete or timeout
    print(f"\n[5/5] Polling pipeline status (every {POLL_INTERVAL}s, max {MAX_POLL_ATTEMPTS * POLL_INTERVAL}s)...")
    attempt = 0
    final_status = None

    while attempt < MAX_POLL_ATTEMPTS:
        time.sleep(POLL_INTERVAL)
        attempt += 1

        resp = requests.get(
            f"{BASE_URL}/api/v1/projects/{project_id}/pipeline/status",
            timeout=10,
        )
        status_data = resp.json().get("data", {})
        current_stage = status_data.get("current_stage", "?")
        progress = status_data.get("progress_percent", 0)
        run_status = status_data.get("status", "unknown")

        print(f"  [{attempt:3d}] status={run_status}  stage={current_stage}  progress={progress}%")

        if run_status == "completed":
            final_status = "completed"
            break
        elif run_status == "failed":
            final_status = "failed"
            error_msg = status_data.get("error", "Unknown error")
            print(f"\n  PIPELINE FAILED: {error_msg}")
            break

    if final_status is None:
        print(f"\n  TIMEOUT: Pipeline did not complete within {MAX_POLL_ATTEMPTS * POLL_INTERVAL}s")
        sys.exit(1)

    # Step 5: Get result
    if final_status == "completed":
        print("\n  Pipeline completed successfully!")
        print("\n  Fetching result...")
        resp = requests.get(
            f"{BASE_URL}/api/v1/projects/{project_id}/pipeline/result",
            timeout=10,
        )
        result_data = resp.json()
        result_payload = result_data.get("data", {})

        final_doc = result_payload.get("final_document", "")
        doc_preview = final_doc[:500] if final_doc else "(empty)"
        print(f"\n  Result status: {result_data.get('status')}")
        print(f"  Document length: {len(final_doc)} chars")
        print(f"  Preview (first 500 chars):\n")
        print("  " + doc_preview.replace("\n", "\n  "))

    print("\n" + "=" * 60)
    print(f"Test completed. Final status: {final_status}")
    print("=" * 60)

    sys.exit(0 if final_status == "completed" else 1)


if __name__ == "__main__":
    main()
