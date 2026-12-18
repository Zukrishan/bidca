from fastapi import APIRouter, HTTPException, Request, Response, Depends, Query, BackgroundTasks
from typing import List, Optional, Literal
from datetime import datetime, timezone, timedelta
import asyncio
import math
import uuid
import secrets
import time
import os
import jwt

from app.config import logger, JWT_ALGORITHM, get_jwt_secret, FRONTEND_URL, COOKIE_SECURE, LOGIN_LOCKOUT_HOURS
from app.email import send_email
from app.email_templates import render_email
import hashlib
from pydantic import BaseModel, EmailStr
from app.pg import get_session
from app.models import User, LoginAttempt, Listing, PasswordResetToken, EmailVerificationToken, default_email_prefs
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
def set_auth_cookie(response: Response, key: str, value: str, max_age: int) -> None:
    response.set_cookie(key=key, value=value, httponly=True, secure=COOKIE_SECURE,
                        samesite="lax", max_age=max_age, path="/")


def clear_auth_cookies(response: Response) -> None:
    for key in ("access_token", "refresh_token"):
        response.delete_cookie(key, path="/", httponly=True, secure=COOKIE_SECURE, samesite="lax")


MAX_LOGIN_ATTEMPTS = 5
LOGIN_FAILED_DETAIL = "Invalid email or password"  # same for unknown email and wrong password (no account enumeration)

# Email confirmation (client spec section 2)
VERIFY_TOKEN_TTL = timedelta(hours=48)
VERIFY_RESEND_MIN_GAP = timedelta(seconds=60)
VERIFY_RESEND_MAX_PER_DAY = 5


def _hash_token(raw: str) -> str:
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


async def issue_verification_email(session: AsyncSession, user_id: str, email: str) -> None:
    """Create a fresh single-use token (older ones stop working) and send the branded confirmation email."""
    now = datetime.now(timezone.utc)
    raw = secrets.token_urlsafe(32)
    await session.execute(
        EmailVerificationToken.__table__.update()
        .where(EmailVerificationToken.user_id == user_id, EmailVerificationToken.used_at.is_(None))
        .values(used_at=now)
    )
    session.add(EmailVerificationToken(user_id=user_id, token_hash=_hash_token(raw), expires_at=now + VERIFY_TOKEN_TTL))
    await session.commit()
    link = f"{FRONTEND_URL}/verify-email?token={raw}"
    text, html = render_email(
        "Confirm your email address",
        ["Welcome to BidCa. Confirm your email address to start bidding and selling. The link below works once, for the next 48 hours."],
        "Confirm my email",
        link,
        footnote="If you did not create a BidCa account, you can ignore this email.",
    )
    await send_email(email, "Confirm your BidCa email address", text, html)


def own_user_summary(row: User) -> dict:
    return {
        "id": row.id,
        "email": row.email,
        "full_name": row.full_name,
        "display_name": row.display_name,
        "avatar_url": row.avatar_url,
        "city": row.city,
        "role": row.role,
        "verification_status": row.verification_status,
        "email_verified": bool(row.email_verified),
        "onboarding_completed": row.onboarding_completed_at is not None,
        "email_prefs": row.email_prefs,
    }


@router.post("/auth/register")
async def register(user_data: UserRegister, response: Response, session: AsyncSession = Depends(get_session)):
    email = user_data.email.lower()

    if user_data.age_confirmed is not True:
        raise HTTPException(status_code=400, detail="You must confirm that you are 19 or older to create an account")
    if user_data.terms_accepted is not True:
        raise HTTPException(status_code=400, detail="You must accept the Terms of Service and Privacy Policy to create an account")

    validate_new_password(user_data.password)

    if user_data.city not in BC_CITIES:
        raise HTTPException(status_code=400, detail="Choose a British Columbia city from the list")

    if not is_valid_bc_postal_code(user_data.postal_code):
        raise HTTPException(status_code=400, detail="Only British Columbia postal codes are accepted (starting with V)")

    existing = (await session.execute(select(User.id).where(User.email == email))).first()
    if existing:
        raise HTTPException(status_code=400, detail="Email already registered")

    user_id = new_id()
    now = datetime.now(timezone.utc)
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
        age_confirmed_at=now,
        terms_accepted_at=now,
    ))
    try:
        await session.commit()
    except IntegrityError:
        await session.rollback()
        raise HTTPException(status_code=400, detail="Email already registered")

    await issue_verification_email(session, user_id, email)

    access_token = create_access_token(user_id, email)
    refresh_token = create_refresh_token(user_id)

    set_auth_cookie(response, "access_token", access_token, 3600)
    set_auth_cookie(response, "refresh_token", refresh_token, 604800)

    return {
        "id": user_id,
        "email": email,
        "full_name": user_data.full_name,
        "display_name": None,
        "avatar_url": None,
        "city": user_data.city,
        "role": "user",
        "verification_status": "unverified",
        "email_verified": False,
        "onboarding_completed": False,
        "email_prefs": default_email_prefs(),
    }


@router.post("/auth/verify-email")
async def verify_email(body: VerifyEmailRequest, session: AsyncSession = Depends(get_session)):
    """Public on purpose: the link is often opened in a different browser than the one that signed up."""
    now = datetime.now(timezone.utc)
    tok = (await session.execute(
        select(EmailVerificationToken).where(EmailVerificationToken.token_hash == _hash_token(body.token)).with_for_update()
    )).scalar_one_or_none()
    if not tok or tok.used_at is not None or tok.expires_at <= now:
        raise HTTPException(status_code=400, detail="This confirmation link has expired or was already used. Request a new one.")
    user = await session.get(User, tok.user_id)
    if not user or user.deleted_at is not None:
        raise HTTPException(status_code=400, detail="This confirmation link has expired or was already used. Request a new one.")
    tok.used_at = now
    if not user.email_verified:
        user.email_verified = True
        user.email_verified_at = now
    await session.commit()
    return {"message": "Your email address is confirmed.", "email_verified": True}


@router.post("/auth/resend-verification")
async def resend_verification(user: dict = Depends(get_current_user), session: AsyncSession = Depends(get_session)):
    if user.get("email_verified"):
        return {"message": "Your email address is already confirmed.", "email_verified": True}
    now = datetime.now(timezone.utc)
    sent = (await session.execute(
        select(EmailVerificationToken.created_at).where(
            EmailVerificationToken.user_id == user["_id"],
            EmailVerificationToken.created_at > now - timedelta(days=1),
        ).order_by(EmailVerificationToken.created_at.desc())
    )).scalars().all()
    if sent and now - sent[0] < VERIFY_RESEND_MIN_GAP:
        wait = int((VERIFY_RESEND_MIN_GAP - (now - sent[0])).total_seconds()) + 1
        raise HTTPException(status_code=429, detail=f"We just sent an email. Wait {wait} seconds before asking for another.")
    if len(sent) >= VERIFY_RESEND_MAX_PER_DAY:
        raise HTTPException(status_code=429, detail="You have asked for too many emails today. Try again tomorrow, or contact support.")
    await issue_verification_email(session, user["_id"], user["email"])
    return {"message": "We sent a new confirmation email. Check your inbox.", "email_verified": False}

@router.post("/auth/login")
async def login(credentials: UserLogin, response: Response, session: AsyncSession = Depends(get_session)):
    email = credentials.email.lower()

    identifier = email  # Use email only for rate limiting (proxy IPs may vary)

    lockout_detail = f"Too many failed sign-in attempts. Try again in {LOGIN_LOCKOUT_HOURS:g} hours."
    attempts = (await session.execute(select(LoginAttempt).where(LoginAttempt.identifier == identifier))).scalars().first()
    if attempts and attempts.count >= MAX_LOGIN_ATTEMPTS:
        lockout_time = attempts.locked_until
        if lockout_time and lockout_time > datetime.now(timezone.utc):
            raise HTTPException(status_code=429, detail=lockout_detail)
        else:
            await session.execute(delete(LoginAttempt).where(LoginAttempt.identifier == identifier))
            await session.commit()

    row = (await session.execute(select(User).where(User.email == email))).scalar_one_or_none()
    if not row:
        new_count = await increment_login_attempts(identifier, session)
        if new_count >= MAX_LOGIN_ATTEMPTS:
            raise HTTPException(status_code=429, detail=lockout_detail)
        raise HTTPException(status_code=401, detail=LOGIN_FAILED_DETAIL)

    if row.deleted_at is not None:
        raise HTTPException(status_code=401, detail=LOGIN_FAILED_DETAIL)

    user = to_dict(row)
    if user.get("is_banned"):
        raise HTTPException(status_code=403, detail="Account has been banned")

    if user.get("is_suspended"):
        raise HTTPException(status_code=403, detail="Account has been suspended")

    if not verify_password(credentials.password, row.password_hash):
        new_count = await increment_login_attempts(identifier, session)
        if new_count >= MAX_LOGIN_ATTEMPTS:
            raise HTTPException(status_code=429, detail=lockout_detail)
        raise HTTPException(status_code=401, detail=LOGIN_FAILED_DETAIL)

    await session.execute(delete(LoginAttempt).where(LoginAttempt.identifier == identifier))
    await session.commit()

    user_id = user["_id"]
    access_token = create_access_token(user_id, email)
    refresh_token = create_refresh_token(user_id)

    set_auth_cookie(response, "access_token", access_token, 3600)
    set_auth_cookie(response, "refresh_token", refresh_token, 604800)

    return {
        **own_user_summary(row),
        "verification_badge": user.get("verification_badge", False),
        "seller_rating": user.get("seller_rating", 0),
        "total_ratings": user.get("total_ratings", 0),
        "positive_percentage": calculate_positive_percentage(user),
    }

async def increment_login_attempts(identifier: str, session: AsyncSession) -> int:
    attempts = (await session.execute(select(LoginAttempt).where(LoginAttempt.identifier == identifier))).scalars().first()
    if attempts:
        attempts.count = attempts.count + 1
        if attempts.count >= MAX_LOGIN_ATTEMPTS:
            attempts.locked_until = datetime.now(timezone.utc) + timedelta(hours=LOGIN_LOCKOUT_HOURS)
        new_count = attempts.count
    else:
        session.add(LoginAttempt(identifier=identifier, count=1))
        new_count = 1
    await session.commit()
    return new_count

@router.post("/auth/logout")
async def logout(response: Response):
    clear_auth_cookies(response)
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
        if not user or user.deleted_at is not None:
            raise HTTPException(status_code=401, detail="User not found")
        access_token = create_access_token(user.id, user.email)
        set_auth_cookie(response, "access_token", access_token, 3600)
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


# Password reset / change
RESET_TOKEN_TTL = timedelta(hours=1)
RESET_MAX_PER_HOUR = 3

class ForgotPasswordRequest(BaseModel):
    email: EmailStr

class ResetPasswordRequest(BaseModel):
    token: str
    new_password: str

class ChangePasswordRequest(BaseModel):
    current_password: str
    new_password: str

def validate_new_password(password: str) -> None:
    # register applies no password rules; this is the single rule set for reset/change
    if len(password) < 8:
        raise HTTPException(status_code=400, detail="Password must be at least 8 characters")
    if len(password.encode("utf-8")) > 72:
        raise HTTPException(status_code=400, detail="Password must be at most 72 bytes")

@router.post("/auth/forgot-password")
async def forgot_password(body: ForgotPasswordRequest, background: BackgroundTasks,
                          session: AsyncSession = Depends(get_session)):
    generic = {"message": "If that email is registered, a reset link has been sent."}
    email = body.email.lower()
    user = (await session.execute(select(User).where(User.email == email))).scalar_one_or_none()
    if not user or user.is_banned:
        return generic
    now = datetime.now(timezone.utc)
    recent = (await session.execute(
        select(func.count()).select_from(PasswordResetToken).where(
            PasswordResetToken.user_id == user.id,
            PasswordResetToken.created_at > now - timedelta(hours=1),
        )
    )).scalar_one()
    if recent >= RESET_MAX_PER_HOUR:
        return generic
    raw = secrets.token_urlsafe(32)
    await session.execute(
        PasswordResetToken.__table__.update()
        .where(PasswordResetToken.user_id == user.id, PasswordResetToken.used_at.is_(None))
        .values(used_at=now)
    )
    session.add(PasswordResetToken(user_id=user.id, token_hash=_hash_token(raw), expires_at=now + RESET_TOKEN_TTL))
    await session.commit()
    link = f"{FRONTEND_URL}/reset-password?token={raw}"
    text, html = render_email(
        "Reset your password",
        ["We received a request to reset your BidCa password. The link below works once, for the next hour."],
        "Choose a new password",
        link,
        footnote="If you did not ask for this, you can ignore this email. Your password stays the same.",
    )
    # Sent after the response so a real account and an unknown address take the same time to answer
    background.add_task(send_email, email, "Reset your BidCa password", text, html)
    return generic

@router.post("/auth/reset-password")
async def reset_password(body: ResetPasswordRequest, session: AsyncSession = Depends(get_session)):
    validate_new_password(body.new_password)
    now = datetime.now(timezone.utc)
    tok = (await session.execute(
        select(PasswordResetToken).where(PasswordResetToken.token_hash == _hash_token(body.token)).with_for_update()
    )).scalar_one_or_none()
    if not tok or tok.used_at is not None or tok.expires_at <= now:
        raise HTTPException(status_code=400, detail="Invalid or expired reset link")
    user = await session.get(User, tok.user_id)
    if not user:
        raise HTTPException(status_code=400, detail="Invalid or expired reset link")
    user.password_hash = hash_password(body.new_password)
    tok.used_at = now
    await session.execute(delete(LoginAttempt).where(LoginAttempt.identifier == user.email.lower()))
    await session.commit()
    return {"message": "Password has been reset"}

@router.post("/auth/change-password")
async def change_password(body: ChangePasswordRequest, user: dict = Depends(get_current_user), session: AsyncSession = Depends(get_session)):
    row = await session.get(User, user["_id"])
    if not row or not verify_password(body.current_password, row.password_hash):
        raise HTTPException(status_code=400, detail="Current password is incorrect")
    validate_new_password(body.new_password)
    row.password_hash = hash_password(body.new_password)
    await session.commit()
    return {"message": "Password updated"}
