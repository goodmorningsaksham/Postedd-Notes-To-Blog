"""Microsoft OAuth2 Authorization Code flow for delegated permissions."""

import logging
from dataclasses import dataclass
from urllib.parse import urlencode

import httpx

from app.config import settings

logger = logging.getLogger(__name__)


class OAuthError(Exception):
    """Raised when an OAuth operation fails."""

    def __init__(self, message: str, error_code: str = "oauth_error"):
        self.message = message
        self.error_code = error_code
        super().__init__(message)


@dataclass
class TokenResponse:
    """Represents the token response from Microsoft identity platform."""

    access_token: str
    refresh_token: str | None
    expires_in: int
    token_type: str
    scope: str


class MicrosoftOAuthService:
    """Handles Microsoft OAuth2 Authorization Code flow for OneNote access."""

    AUTHORITY = "https://login.microsoftonline.com/{tenant_id}"
    SCOPES = ["Notes.Read", "Notes.Read.All", "User.Read", "offline_access"]

    def __init__(self):
        self._client_id = settings.MS_CLIENT_ID
        self._client_secret = settings.MS_CLIENT_SECRET
        self._tenant_id = settings.MS_TENANT_ID or "common"

    @property
    def _authority_url(self) -> str:
        return self.AUTHORITY.format(tenant_id=self._tenant_id)

    def _build_authorize_url(self) -> str:
        return f"{self._authority_url}/oauth2/v2.0/authorize"

    def _build_token_url(self) -> str:
        return f"{self._authority_url}/oauth2/v2.0/token"

    def get_auth_url(self, redirect_uri: str, state: str) -> str:
        """Build the /authorize URL with proper scopes.

        Args:
            redirect_uri: The URI Microsoft will redirect back to after auth.
            state: A CSRF protection token (use secrets.token_urlsafe).

        Returns:
            The full authorization URL the user should be redirected to.
        """
        params = {
            "client_id": self._client_id,
            "response_type": "code",
            "redirect_uri": redirect_uri,
            "scope": " ".join(self.SCOPES),
            "state": state,
            "prompt": "consent",
            "response_mode": "query",
        }
        return f"{self._build_authorize_url()}?{urlencode(params)}"

    async def exchange_code(self, code: str, redirect_uri: str) -> TokenResponse:
        """Exchange an authorization code for access and refresh tokens.

        Args:
            code: The authorization code received from Microsoft.
            redirect_uri: Must match the redirect_uri used in the auth request.

        Returns:
            TokenResponse with access_token, refresh_token, etc.

        Raises:
            OAuthError: If the token exchange fails.
        """
        data = {
            "client_id": self._client_id,
            "client_secret": self._client_secret,
            "code": code,
            "redirect_uri": redirect_uri,
            "grant_type": "authorization_code",
            "scope": " ".join(self.SCOPES),
        }

        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                self._build_token_url(),
                data=data,
                headers={"Content-Type": "application/x-www-form-urlencoded"},
            )

        if response.status_code != 200:
            error_data = response.json()
            error_desc = error_data.get("error_description", "Token exchange failed")
            error_code = error_data.get("error", "token_exchange_error")
            logger.error(
                "[OAuth] Token exchange failed: %s - %s", error_code, error_desc
            )
            raise OAuthError(error_desc, error_code=error_code)

        body = response.json()
        return TokenResponse(
            access_token=body["access_token"],
            refresh_token=body.get("refresh_token"),
            expires_in=body.get("expires_in", 3600),
            token_type=body.get("token_type", "Bearer"),
            scope=body.get("scope", ""),
        )

    async def refresh_access_token(self, refresh_token: str) -> TokenResponse:
        """Refresh an expired access token using the refresh token.

        Args:
            refresh_token: The refresh token stored from a previous exchange.

        Returns:
            TokenResponse with a new access_token (and possibly rotated refresh_token).

        Raises:
            OAuthError: If the refresh fails (e.g., refresh token revoked).
        """
        data = {
            "client_id": self._client_id,
            "client_secret": self._client_secret,
            "refresh_token": refresh_token,
            "grant_type": "refresh_token",
            "scope": " ".join(self.SCOPES),
        }

        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                self._build_token_url(),
                data=data,
                headers={"Content-Type": "application/x-www-form-urlencoded"},
            )

        if response.status_code != 200:
            error_data = response.json()
            error_desc = error_data.get("error_description", "Token refresh failed")
            error_code = error_data.get("error", "token_refresh_error")
            logger.error(
                "[OAuth] Token refresh failed: %s - %s", error_code, error_desc
            )
            raise OAuthError(error_desc, error_code=error_code)

        body = response.json()
        return TokenResponse(
            access_token=body["access_token"],
            refresh_token=body.get("refresh_token", refresh_token),
            expires_in=body.get("expires_in", 3600),
            token_type=body.get("token_type", "Bearer"),
            scope=body.get("scope", ""),
        )
