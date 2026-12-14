from fastapi import APIRouter, HTTPException, Request, Response, Depends, Query, BackgroundTasks, UploadFile, File
from fastapi.responses import FileResponse
from typing import List, Optional, Literal
from datetime import datetime, timezone, timedelta
import asyncio
import math
import uuid
import secrets
import time
import os
import jwt

from app.config import logger, JWT_ALGORITHM, get_jwt_secret, UPLOAD_DIR
from sqlalchemy import select, or_
from app.pg import session_scope
from app.models import Verification
from app.security import hash_password, verify_password, create_access_token, create_refresh_token
from app.deps import get_current_user, get_optional_user, require_admin
from app.constants import *
from app.schemas import *
from app.realtime import sio, broadcast_bid_update, broadcast_auction_end, send_user_notification, create_notification

router = APIRouter()

# Image uploads
# Listing photos are public; verification documents (ID, selfie) are private and admin-only.
# Files are stored on the server's disk under UPLOAD_DIR.
MAX_UPLOAD_BYTES = 10 * 1024 * 1024
IMAGE_SIGNATURES = {
    b"\xff\xd8\xff": "jpg",
    b"\x89PNG\r\n\x1a\n": "png",
    b"GIF87a": "gif",
    b"GIF89a": "gif",
}

def detect_image_ext(data: bytes) -> Optional[str]:
    for sig, ext in IMAGE_SIGNATURES.items():
        if data.startswith(sig):
            return ext
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "webp"
    return None

@router.post("/uploads")
async def upload_image(
    file: UploadFile = File(...),
    kind: Literal["listing", "verification"] = Query("listing"),
    user: dict = Depends(get_current_user)
):
    data = await file.read(MAX_UPLOAD_BYTES + 1)
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="Image is too large (max 10 MB)")
    ext = detect_image_ext(data)
    if not ext:
        raise HTTPException(status_code=400, detail="Only JPG, PNG, WEBP or GIF images are allowed")

    name = f"{uuid.uuid4().hex}.{ext}"

    sub = "public/listings" if kind == "listing" else "private/verification"
    target_dir = UPLOAD_DIR / sub
    target_dir.mkdir(parents=True, exist_ok=True)
    (target_dir / name).write_bytes(data)

    if kind == "listing":
        return {"url": f"/uploads/listings/{name}"}
    return {"url": f"/api/uploads/private/{name}"}

@router.get("/uploads/private/{name}")
async def get_private_upload(name: str, request: Request):
    user = await get_current_user(request)
    if not (len(name) <= 40 and name.replace(".", "").isalnum()):
        raise HTTPException(status_code=404, detail="Not found")
    url = f"/api/uploads/private/{name}"
    if user.get("role") != "admin":
        async with session_scope() as session:
            owns = (await session.execute(
                select(Verification.id).where(
                    Verification.user_id == user["_id"],
                    or_(Verification.government_id_url == url, Verification.selfie_url == url),
                ).limit(1)
            )).first()
        if not owns:
            raise HTTPException(status_code=403, detail="Not allowed")
    path = UPLOAD_DIR / "private" / "verification" / name
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Not found")
    return FileResponse(path, headers={"Cache-Control": "private, max-age=3600"})
