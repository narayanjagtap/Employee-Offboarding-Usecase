"""Isolated OAuth 2.0 Client Credentials token router (/v1/oauth/token)."""

import base64
from fastapi import APIRouter, Depends, Form, Header
from fastapi.responses import JSONResponse

from app.core import database as core_database
from app.core.config import get_settings
from app.domains.auth_service import OAuthTokenError, issue_client_credentials_token
from app.schemas.auth import OAuthErrorResponse, OAuthTokenResponse

router = APIRouter(tags=["IsolatedAuth"])


def _parse_basic_auth(auth_header: str | None) -> tuple[str | None, str | None]:
    if not auth_header or not auth_header.lower().startswith("basic "):
        return None, None
    try:
        decoded = base64.b64decode(auth_header.split(" ", 1)[1].strip()).decode("utf-8")
        cid, csec = decoded.split(":", 1)
        return cid, csec
    except Exception:
        return None, None


@router.post(
    "/v1/oauth/token",
    operation_id="issueOAuthToken",
    response_model=OAuthTokenResponse,
    responses={400: {"model": OAuthErrorResponse}, 401: {"model": OAuthErrorResponse}},
)
def issue_token(
    grant_type: str | None = Form(default=None),
    client_id: str | None = Form(default=None),
    client_secret: str | None = Form(default=None),
    scope: str | None = Form(default=None),
    authorization: str | None = Header(default=None, alias="Authorization"),
):
    """Issue isolated opaque SHA-256-hashed Bearer access token for simulator runtime calls."""
    basic_id, basic_secret = _parse_basic_auth(authorization)
    effective_id = client_id or basic_id
    effective_secret = client_secret or basic_secret
    cfg = get_settings()

    try:
        return core_database.run_in_immediate_tx(
            core_database.SessionLocal,
            lambda db: issue_client_credentials_token(
                db,
                grant_type=grant_type,
                client_id=effective_id,
                client_secret=effective_secret,
                scope=scope,
                ttl_seconds=cfg.sim_token_ttl_seconds,
            ),
        )
    except OAuthTokenError as exc:
        return JSONResponse(
            status_code=exc.http_status,
            content=OAuthErrorResponse(error=exc.error, error_description=exc.description).model_dump(),
        )
