from fastapi import HTTPException, Request
from typing import Optional
from datetime import datetime, timezone, timedelta
import jwt

from app.config import JWT_ALGORITHM, get_jwt_secret
from app.pg import session_scope
from app.models import User
from app.serialize import to_dict, user_payload

# Auth helper
async def get_current_user(request: Request) -> dict:
    token = request.cookies.get("access_token")
    if not token:
        auth_header = request.headers.get("Authorization", "")
        if auth_header.startswith("Bearer "):
            token = auth_header[7:]
    if not token:
        raise HTTPException(status_code=401, detail="Not authenticated")
    try:
        payload = jwt.decode(token, get_jwt_secret(), algorithms=[JWT_ALGORITHM])
        if payload.get("type") != "access":
            raise HTTPException(status_code=401, detail="Invalid token type")
        async with session_scope() as session:
            row = await session.get(User, str(payload["sub"]))
            if not row:
                raise HTTPException(status_code=401, detail="User not found")
            if row.deleted_at is not None:
                raise HTTPException(status_code=401, detail="User not found")
            return user_payload(row)
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Token expired")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=401, detail="Invalid token")

async def get_optional_user(request: Request) -> Optional[dict]:
    try:
        return await get_current_user(request)
    except HTTPException:
        return None

async def require_admin(request: Request) -> dict:
    user = await get_current_user(request)
    if user.get("role") != "admin":
        raise HTTPException(status_code=403, detail="Admin access required")
    return user


EMAIL_UNVERIFIED_DETAIL = "Please confirm your email address first."


async def get_verified_user(request: Request) -> dict:
    """Like get_current_user, but 403 until the user has confirmed their email address.
    Use it on every route that creates or commits something (bids, offers, listings, feedback, reports, ID)."""
    user = await get_current_user(request)
    if not user.get("email_verified") and user.get("role") != "admin":
        raise HTTPException(status_code=403, detail=EMAIL_UNVERIFIED_DETAIL)
    return user
