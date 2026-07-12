"""Microsoft Graph API client for OneNote operations."""

import logging
from typing import Any

import httpx

logger = logging.getLogger(__name__)


class TokenExpiredError(Exception):
    """Raised when the access token is expired or invalid (HTTP 401)."""

    pass


class GraphApiError(Exception):
    """Raised when a Graph API call returns a non-success status."""

    def __init__(self, status_code: int, message: str, error_code: str = ""):
        self.status_code = status_code
        self.message = message
        self.error_code = error_code
        super().__init__(f"Graph API {status_code}: {error_code} - {message}")


class GraphClient:
    """Low-level client for Microsoft Graph API calls."""

    BASE_URL = "https://graph.microsoft.com/v1.0"

    def __init__(self, access_token: str):
        self.access_token = access_token
        self._client = httpx.AsyncClient(
            base_url=self.BASE_URL,
            headers={
                "Authorization": f"Bearer {access_token}",
                "Accept": "application/json",
            },
            timeout=30.0,
        )

    async def close(self) -> None:
        """Close the underlying httpx client."""
        await self._client.aclose()

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        await self.close()

    async def _request(
        self, method: str, path: str, accept: str | None = None
    ) -> httpx.Response:
        """Make a request to Graph API with error handling.

        Args:
            method: HTTP method (GET, POST, etc.)
            path: API path relative to BASE_URL.
            accept: Override Accept header (e.g., for HTML content).

        Returns:
            The httpx Response object.

        Raises:
            TokenExpiredError: If the server returns 401.
            GraphApiError: For other non-success responses.
        """
        headers = {}
        if accept:
            headers["Accept"] = accept

        response = await self._client.request(method, path, headers=headers)

        if response.status_code == 401:
            logger.warning("[Graph] Token expired or invalid (401) for %s", path)
            raise TokenExpiredError(
                "Access token is expired or invalid. Re-authentication required."
            )

        if response.status_code >= 400:
            error_body = response.json() if response.headers.get("content-type", "").startswith("application/json") else {}
            error_info = error_body.get("error", {})
            message = error_info.get("message", response.text[:200])
            code = error_info.get("code", "")
            logger.error(
                "[Graph] API error %d on %s: %s - %s",
                response.status_code,
                path,
                code,
                message,
            )
            raise GraphApiError(response.status_code, message, error_code=code)

        return response

    async def _get_json(self, path: str) -> Any:
        """GET a JSON response from Graph API."""
        response = await self._request("GET", path)
        return response.json()

    async def _get_all_pages(self, path: str) -> list[dict]:
        """GET all pages of a paginated Graph API response.

        Follows @odata.nextLink until no more pages remain.
        """
        results: list[dict] = []
        current_url = path

        while current_url:
            response = await self._request("GET", current_url)
            body = response.json()
            results.extend(body.get("value", []))

            next_link = body.get("@odata.nextLink")
            if next_link:
                # nextLink is a full URL; strip the base to keep using the client
                if next_link.startswith(self.BASE_URL):
                    current_url = next_link[len(self.BASE_URL):]
                else:
                    # Fallback: use the full URL directly
                    resp = await self._client.get(
                        next_link,
                        headers={"Authorization": f"Bearer {self.access_token}"},
                    )
                    if resp.status_code == 401:
                        raise TokenExpiredError("Access token expired during pagination.")
                    if resp.status_code >= 400:
                        break
                    page_body = resp.json()
                    results.extend(page_body.get("value", []))
                    next_link = page_body.get("@odata.nextLink")
                    if not next_link:
                        break
                    continue
            else:
                break

        return results

    async def get_user_profile(self) -> dict:
        """GET /me - Retrieve the authenticated user's profile.

        Returns:
            Dict with user profile fields (displayName, mail, id, etc.)
        """
        return await self._get_json("/me")

    async def list_notebooks(self) -> list[dict]:
        """GET /me/onenote/notebooks - List all notebooks for the user.

        Returns:
            List of notebook objects with id, displayName, etc.
        """
        return await self._get_all_pages("/me/onenote/notebooks")

    async def list_sections(self, notebook_id: str) -> list[dict]:
        """GET /me/onenote/notebooks/{id}/sections - List sections in a notebook.

        Args:
            notebook_id: The ID of the notebook.

        Returns:
            List of section objects with id, displayName, etc.
        """
        return await self._get_all_pages(
            f"/me/onenote/notebooks/{notebook_id}/sections"
        )

    async def list_pages(self, section_id: str) -> list[dict]:
        """GET /me/onenote/sections/{id}/pages - List pages in a section.

        Args:
            section_id: The ID of the section.

        Returns:
            List of page objects with id, title, createdDateTime, etc.
        """
        return await self._get_all_pages(f"/me/onenote/sections/{section_id}/pages")

    async def get_page_content(self, page_id: str) -> str:
        """GET /me/onenote/pages/{id}/content - Get page HTML content.

        Args:
            page_id: The ID of the page.

        Returns:
            The HTML content of the page as a string.
        """
        response = await self._request(
            "GET",
            f"/me/onenote/pages/{page_id}/content",
            accept="text/html",
        )
        return response.text

    async def get_page_preview(self, page_id: str) -> dict:
        """GET /me/onenote/pages/{id}/preview - Get page preview info.

        Args:
            page_id: The ID of the page.

        Returns:
            Dict with previewText and links.
        """
        return await self._get_json(f"/me/onenote/pages/{page_id}/preview")
