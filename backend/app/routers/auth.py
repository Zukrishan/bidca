from fastapi import APIRouter, HTTPException, Request, Response, Depends, Query, BackgroundTasks
from typing import List, Optional, Literal
from datetime import datetime, timezone, timedelta
from bson import ObjectId
import asyncio
import math
import uuid
import secrets
import time
import os
import jwt
import cloudinary
import cloudinary.utils

from app.config import logger, JWT_ALGORITHM, get_jwt_secret
from app.db import db
from app.pg import get_session
from app.models import User, LoginAttempt, Listing
from app.serialize import to_dict
from app.ids import new_id
from sqlalchemy import select, func, delete
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from app.security import hash_password, verify_password, create_access_token, create_refresh_token
from app.deps import get_current_user, get_optional_user, require_admin
from app.constants import *
from app.schemas import *
from app.realtime import sio, broadcast_bid_update, broadcast_auction_end, send_user_notification, create_notification

router = APIRouter()

# Auth endpoints
@router.post("/auth/register")
async def register(user_data: UserRegister, response: Response, session: AsyncSession = Depends(get_session)):
    email = user_data.email.lower()
    
    if not is_valid_bc_postal_code(user_data.postal_code):
        raise HTTPException(status_code=400, detail="Only British Columbia postal codes are accepted (starting with V)")
    
    existing = (await session.execute(select(User.id).where(User.email == email))).first()
    if existing:
        raise HTTPException(status_code=400, detail="Email already registered")
    
    user_id = new_id()
    session.add(User(
        id=user_id,
        email=email,
        password_hash=hash_password(user_data.password),
        full_name=user_data.full_name,
        city=user_data.city,
        postal_code=user_data.postal_code.upper().replace(" ", ""),
        province=user_data.province,
        role="user",
        verification_status="unverified",
    ))
    try:
        await session.commit()
    except IntegrityError:
        await session.rollback()
        raise HTTPException(status_code=400, detail="Email already registered")
    
    access_token = create_access_token(user_id, email)
    refresh_token = create_refresh_token(user_id)
    
    response.set_cookie(key="access_token", value=access_token, httponly=True, secure=False, samesite="lax", max_age=3600, path="/")
    response.set_cookie(key="refresh_token", value=refresh_token, httponly=True, secure=False, samesite="lax", max_age=604800, path="/")
    
    return {
        "id": user_id,
        "email": email,
        "full_name": user_data.full_name,
        "city": user_data.city,
        "role": "user",
        "verification_status": "unverified"
    }

@router.post("/auth/login")
async def login(credentials: UserLogin, response: Response, session: AsyncSession = Depends(get_session)):
    email = credentials.email.lower()
    
    identifier = email  # Use email only for rate limiting (proxy IPs may vary)
    
    attempts = (await session.execute(select(LoginAttempt).where(LoginAttempt.identifier == identifier))).scalars().first()
    if attempts and attempts.count >= 5:
        lockout_time = attempts.locked_until
        if lockout_time and lockout_time > datetime.now(timezone.utc):
            raise HTTPException(status_code=429, detail="Too many login attempts. Try again later.")
        else:
            await session.execute(delete(LoginAttempt).where(LoginAttempt.identifier == identifier))
            await session.commit()
    
    row = (await session.execute(select(User).where(User.email == email))).scalar_one_or_none()
    if not row:
        new_count = await increment_login_attempts(identifier, session)
        if new_count >= 5:
            raise HTTPException(status_code=429, detail="Too many login attempts. Try again later.")
        raise HTTPException(status_code=401, detail="Invalid credentials")
    
    user = to_dict(row)
    if user.get("is_banned"):
        raise HTTPException(status_code=403, detail="Account has been banned")
    
    if user.get("is_suspended"):
        raise HTTPException(status_code=403, detail="Account has been suspended")
    
    if not verify_password(credentials.password, row.password_hash):
        new_count = await increment_login_attempts(identifier, session)
        if new_count >= 5:
            raise HTTPException(status_code=429, detail="Too many login attempts. Try again later.")
        raise HTTPException(status_code=401, detail="Invalid credentials")
    
    await session.execute(delete(LoginAttempt).where(LoginAttempt.identifier == identifier))
    await session.commit()
    
    user_id = user["_id"]
    access_token = create_access_token(user_id, email)
    refresh_token = create_refresh_token(user_id)
    
    response.set_cookie(key="access_token", value=access_token, httponly=True, secure=False, samesite="lax", max_age=3600, path="/")
    response.set_cookie(key="refresh_token", value=refresh_token, httponly=True, secure=False, samesite="lax", max_age=604800, path="/")
    
    return {
        "id": user_id,
        "email": user["email"],
        "full_name": user["full_name"],
        "city": user["city"],
        "role": user["role"],
        "verification_status": user["verification_status"],
        "verification_badge": user.get("verification_badge", False),
        "seller_rating": user.get("seller_rating", 0),
        "total_ratings": user.get("total_ratings", 0),
        "positive_percentage": calculate_positive_percentage(user)
    }

async def increment_login_attempts(identifier: str, session: AsyncSession) -> int:
    attempts = (await session.execute(select(LoginAttempt).where(LoginAttempt.identifier == identifier))).scalars().first()
    if attempts:
        attempts.count = attempts.count + 1
        if attempts.count >= 5:
            attempts.locked_until = datetime.now(timezone.utc) + timedelta(minutes=15)
        new_count = attempts.count
    else:
        session.add(LoginAttempt(identifier=identifier, count=1))
        new_count = 1
    await session.commit()
    return new_count

@router.post("/auth/logout")
async def logout(response: Response):
    response.delete_cookie("access_token", path="/")
    response.delete_cookie("refresh_token", path="/")
    return {"message": "Logged out successfully"}

@router.get("/auth/me")
async def get_me(user: dict = Depends(get_current_user)):
    return user

@router.post("/auth/refresh")
async def refresh_token(request: Request, response: Response, session: AsyncSession = Depends(get_session)):
    token = request.cookies.get("refresh_token")
    if not token:
        raise HTTPException(status_code=401, detail="No refresh token")
    try:
        payload = jwt.decode(token, get_jwt_secret(), algorithms=[JWT_ALGORITHM])
        if payload.get("type") != "refresh":
            raise HTTPException(status_code=401, detail="Invalid token type")
        user = await session.get(User, str(payload["sub"]))
        if not user:
            raise HTTPException(status_code=401, detail="User not found")
        access_token = create_access_token(user.id, user.email)
        response.set_cookie(key="access_token", value=access_token, httponly=True, secure=False, samesite="lax", max_age=3600, path="/")
        return {"message": "Token refreshed"}
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=401, detail="Invalid refresh token")

# User Profile (public)
@router.get("/users/{user_id}/profile")
async def get_user_profile(user_id: str, session: AsyncSession = Depends(get_session)):
    row = await session.get(User, user_id)
    if not row:
        raise HTTPException(status_code=404, detail="User not found")
    user = to_dict(row)
    
    # Get active listings
    active_listings = (await session.execute(
        select(func.count()).select_from(Listing).where(Listing.seller_id == row.id, Listing.status == "active")
    )).scalar_one()
    
    return {
        "id": user["_id"],
        "full_name": user["full_name"],
        "city": user["city"],
        "province": user.get("province") or "British Columbia",
        "verification_badge": user.get("verification_badge", False),
        "seller_rating": user.get("seller_rating", 0),
        "total_ratings": user.get("total_ratings", 0),
        "positive_percentage": calculate_positive_percentage(user),
        "total_sales": user.get("total_sales", 0),
        "active_listings": active_listings,
        "member_since": user.get("created_at")
    }
