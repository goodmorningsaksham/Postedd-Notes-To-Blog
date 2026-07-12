"""Microsoft OAuth2 authentication endpoints."""

import logging
import secrets
from datetime import datetime, timezone, timedelta

from fastapi import APIRouter, Depends, Query, Request, Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.models.database import get_db
from app.models.user_connection import UserConnection
from app.services.microsoft.oauth import MicrosoftOAuthService, OAuthError
from app.services.microsoft.graph_client import GraphClient, TokenExpiredError

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/auth/microsoft", tags=["Auth"])

# In-memory state store for CSRF protection.
# In production, use Redis or a signed cookie.
_pending_states: dict[str, dict] = {}


def _get_redirect_uri() -> str:
    """Get the configured OAuth redirect URI."""
    return settings.MS_REDIRECT_URI


def _get_frontend_url() -> str:
    """Get the configured frontend URL for post-auth redirects."""
    return settings.FRONTEND_URL


@router.get("/login")
async def microsoft_login(
    user_id: str = Query(default="anonymous", description="Local user identifier"),
):
    """Initiate Microsoft OAuth2 login flow.

    Returns the authorization URL the frontend should redirect the user to.
    """
    if not settings.MS_CLIENT_ID:
        return {
            "status": 400,
            "message": "Microsoft OAuth is not configured",
            "data": None,
        }

    oauth_service = MicrosoftOAuthService()
    state = secrets.token_urlsafe(32)

    # Store state for CSRF validation on callback
    _pending_states[state] = {
        "user_id": user_id,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }

    redirect_uri = _get_redirect_uri()
    auth_url = oauth_service.get_auth_url(redirect_uri=redirect_uri, state=state)

    return {
        "status": 200,
        "message": "Authorization URL generated",
        "data": {
            "auth_url": auth_url,
            "state": state,
        },
    }


@router.get("/callback")
async def microsoft_callback(
    code: str | None = Query(default=None),
    state: str | None = Query(default=None),
    error: str | None = Query(default=None),
    error_description: str | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
):
    """Handle OAuth2 callback from Microsoft.

    Exchanges the authorization code for tokens and stores the connection.
    """
    frontend_url = _get_frontend_url()

    # Handle user denial or other errors from Microsoft
    if error:
        logger.warning("[OAuth] Callback error: %s - %s", error, error_description)
        return {
            "status": 400,
            "message": error_description or f"OAuth error: {error}",
            "data": {"error": error, "error_description": error_description},
        }

    # Validate state for CSRF protection
    if not state or state not in _pending_states:
        logger.warning("[OAuth] Invalid or missing state parameter")
        return {
            "status": 400,
            "message": "Invalid state parameter. Possible CSRF attack or expired session.",
            "data": None,
        }

    state_data = _pending_states.pop(state)
    user_id = state_data["user_id"]

    # Validate code is present
    if not code:
        return {
            "status": 400,
            "message": "No authorization code received",
            "data": None,
        }

    # Exchange code for tokens
    oauth_service = MicrosoftOAuthService()
    redirect_uri = _get_redirect_uri()

    try:
        token_response = await oauth_service.exchange_code(
            code=code, redirect_uri=redirect_uri
        )
    except OAuthError as e:
        logger.error("[OAuth] Code exchange failed: %s", e.message)
        return {
            "status": 400,
            "message": f"Token exchange failed: {e.message}",
            "data": {"error_code": e.error_code},
        }

    # Fetch user profile from Graph API
    profile_data = None
    try:
        async with GraphClient(token_response.access_token) as graph:
            profile_data = await graph.get_user_profile()
    except Exception as e:
        logger.warning("[OAuth] Could not fetch user profile: %s", str(e))

    # Calculate token expiry
    expires_at = datetime.now(timezone.utc) + timedelta(
        seconds=token_response.expires_in
    )

    # Upsert the user connection
    stmt = select(UserConnection).where(
        UserConnection.user_id == user_id,
        UserConnection.provider == "microsoft",
    )
    result = await db.execute(stmt)
    connection = result.scalar_one_or_none()

    if connection:
        connection.access_token = token_response.access_token
        connection.refresh_token = token_response.refresh_token
        connection.expires_at = expires_at
        connection.scopes = token_response.scope
        connection.profile_data = profile_data
    else:
        connection = UserConnection(
            user_id=user_id,
            provider="microsoft",
            access_token=token_response.access_token,
            refresh_token=token_response.refresh_token,
            expires_at=expires_at,
            scopes=token_response.scope,
            profile_data=profile_data,
        )
        db.add(connection)

    await db.commit()

    logger.info("[OAuth] Successfully connected Microsoft account for user: %s", user_id)

    return {
        "status": 200,
        "message": "Microsoft account connected successfully",
        "data": {
            "user_id": user_id,
            "provider": "microsoft",
            "display_name": profile_data.get("displayName") if profile_data else None,
            "email": profile_data.get("mail") or profile_data.get("userPrincipalName") if profile_data else None,
            "connected_at": datetime.now(timezone.utc).isoformat(),
        },
    }


@router.get("/status")
async def microsoft_status(
    user_id: str = Query(default="anonymous", description="Local user identifier"),
    db: AsyncSession = Depends(get_db),
):
    """Check if the user has a valid Microsoft connection.

    Returns connection status and basic profile info if connected.
    """
    stmt = select(UserConnection).where(
        UserConnection.user_id == user_id,
        UserConnection.provider == "microsoft",
    )
    result = await db.execute(stmt)
    connection = result.scalar_one_or_none()

    if not connection:
        return {
            "status": 200,
            "message": "No Microsoft connection found",
            "data": {
                "connected": False,
                "user_id": user_id,
            },
        }

    # Check if token is expired
    is_expired = False
    if connection.expires_at:
        is_expired = datetime.now(timezone.utc) >= connection.expires_at

    # If expired but we have a refresh token, attempt refresh
    if is_expired and connection.refresh_token:
        try:
            oauth_service = MicrosoftOAuthService()
            token_response = await oauth_service.refresh_access_token(
                connection.refresh_token
            )
            connection.access_token = token_response.access_token
            connection.refresh_token = token_response.refresh_token or connection.refresh_token
            connection.expires_at = datetime.now(timezone.utc) + timedelta(
                seconds=token_response.expires_in
            )
            connection.scopes = token_response.scope
            await db.commit()
            is_expired = False
            logger.info("[OAuth] Refreshed token for user: %s", user_id)
        except OAuthError as e:
            logger.warning("[OAuth] Token refresh failed for user %s: %s", user_id, e.message)
            is_expired = True

    return {
        "status": 200,
        "message": "Connection status retrieved",
        "data": {
            "connected": True,
            "expired": is_expired,
            "user_id": user_id,
            "provider": "microsoft",
            "display_name": connection.profile_data.get("displayName") if connection.profile_data else None,
            "email": (
                connection.profile_data.get("mail")
                or connection.profile_data.get("userPrincipalName")
            )
            if connection.profile_data
            else None,
            "scopes": connection.scopes,
            "expires_at": connection.expires_at.isoformat() if connection.expires_at else None,
        },
    }


@router.post("/disconnect")
async def microsoft_disconnect(
    user_id: str = Query(default="anonymous", description="Local user identifier"),
    db: AsyncSession = Depends(get_db),
):
    """Remove the stored Microsoft connection for a user.

    This revokes local token storage. The user must re-authenticate to reconnect.
    """
    stmt = select(UserConnection).where(
        UserConnection.user_id == user_id,
        UserConnection.provider == "microsoft",
    )
    result = await db.execute(stmt)
    connection = result.scalar_one_or_none()

    if not connection:
        return {
            "status": 404,
            "message": "No Microsoft connection found for this user",
            "data": None,
        }

    await db.delete(connection)
    await db.commit()

    logger.info("[OAuth] Disconnected Microsoft account for user: %s", user_id)

    return {
        "status": 200,
        "message": "Microsoft account disconnected successfully",
        "data": {"user_id": user_id, "provider": "microsoft"},
    }
