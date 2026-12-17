"""API-AUTH-01 token endpoint."""
from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.errors import DomainError
from app.security import oauth, ratelimit

router = APIRouter(tags=["auth"])


@router.post("/auth/v1/token")
async def token(request: Request, db: Session = Depends(get_db)):
    ctype = request.headers.get("content-type", "")
    if not ctype.startswith("application/x-www-form-urlencoded"):
        return JSONResponse({"error": "invalid_request", "error_description": "Content-Type must be application/x-www-form-urlencoded"}, 400)
    form = {k: v for k, v in (await request.form()).items() if isinstance(v, str)}
    hdr = request.headers.get("authorization")
    key = "anon"
    try:
        cid, _, _ = oauth._client_auth(hdr, form)
        key = (cid or "anon")[:64]
    except oauth.OAuthError:
        pass
    try:
        ratelimit.check(f"tok:{key}", 30)
    except DomainError as e:
        return JSONResponse({"error": "slow_down"}, 429, headers=e.headers)
    try:
        out = oauth.issue(db, hdr, form, request.state.request_id)
    except oauth.OAuthError as e:
        body = {"error": e.error}
        if e.description:
            body["error_description"] = e.description
        h = {"WWW-Authenticate": "ID"} if e.status == 401 else {}
        return JSONResponse(body, e.status, headers={**h, "Cache-Control": "no-store"})
    return JSONResponse(out, headers={"Cache-Control": "no-store", "Pragma": "no-cache"})
