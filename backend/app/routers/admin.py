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
import cloudinary
import cloudinary.utils

from app.config import logger, JWT_ALGORITHM, get_jwt_secret
from sqlalchemy import select, func, update, delete, or_
from sqlalchemy.ext.asyncio import AsyncSession
from app.pg import get_session
from app.models import User, Listing, Bid, Transaction, Verification, Report
from app.serialize import to_dict, to_dicts
from app.security import hash_password, verify_password, create_access_token, create_refresh_token
from app.deps import get_current_user, get_optional_user, require_admin
from app.constants import *
from app.schemas import *
from app.realtime import sio, broadcast_bid_update, broadcast_auction_end, send_user_notification, create_notification

router = APIRouter()

# Verification
@router.post("/verification/submit")
async def submit_verification(data: VerificationSubmit, user: dict = Depends(get_current_user),
                              session: AsyncSession = Depends(get_session)):
    if user["verification_status"] == "verified":
        raise HTTPException(status_code=400, detail="Already verified")

    session.add(Verification(
        user_id=user["_id"],
        user_email=user["email"],
        user_name=user["full_name"],
        government_id_url=data.government_id_url,
        selfie_url=data.selfie_url,
        status="pending",
    ))
    await session.execute(update(User).where(User.id == user["_id"]).values(verification_status="pending"))
    await session.commit()

    return {"message": "Verification submitted"}

@router.get("/verification/status")
async def get_verification_status(user: dict = Depends(get_current_user),
                                  session: AsyncSession = Depends(get_session)):
    verification = (await session.execute(
        select(Verification).where(Verification.user_id == user["_id"])
        .order_by(Verification.created_at.desc(), Verification.id.desc()).limit(1)
    )).scalar_one_or_none()
    return {
        "verification_status": user["verification_status"],
        "verification_badge": user.get("verification_badge", False),
        "submission": to_dict(verification) if verification else None
    }

async def _count(session, model, *where):
    return (await session.execute(select(func.count()).select_from(model).where(*where))).scalar_one()

# Admin endpoints
@router.get("/admin/stats")
async def admin_get_stats(admin: dict = Depends(require_admin), session: AsyncSession = Depends(get_session)):
    total_users = await _count(session, User)
    total_listings = await _count(session, Listing)
    active_auctions = await _count(session, Listing, Listing.status == "active")
    pending_listings = await _count(session, Listing, Listing.status == "pending")
    pending_verifications = await _count(session, Verification, Verification.status == "pending")
    total_bids = await _count(session, Bid)
    total_transactions = await _count(session, Transaction)
    pending_reports = await _count(session, Report, Report.status == "pending")

    total = (await session.execute(select(func.coalesce(func.sum(Transaction.amount), 0)))).scalar_one()
    total_gmv = float(total)
    platform_revenue = 0  # Platform fee is free for now

    return {
        "total_users": total_users,
        "total_listings": total_listings,
        "active_auctions": active_auctions,
        "pending_listings": pending_listings,
        "pending_verifications": pending_verifications,
        "total_bids": total_bids,
        "total_transactions": total_transactions,
        "pending_reports": pending_reports,
        "total_gmv": total_gmv,
        "platform_revenue": platform_revenue
    }

@router.get("/admin/listings")
async def admin_get_listings(
    status: Optional[str] = None,
    page: int = 1,
    limit: int = 20,
    admin: dict = Depends(require_admin),
    session: AsyncSession = Depends(get_session)
):
    where = []
    if status:
        where.append(Listing.status == status)

    skip = max((page - 1) * limit, 0)
    rows = (await session.execute(
        select(Listing).where(*where).order_by(Listing.created_at.desc(), Listing.id.desc())
        .offset(skip).limit(max(limit, 0))
    )).scalars().all()

    total = await _count(session, Listing, *where)
    return {"listings": to_dicts(rows), "total": total, "page": page}

@router.put("/admin/listings/{listing_id}")
async def admin_update_listing(listing_id: str, update_data: ListingUpdate, admin: dict = Depends(require_admin),
                               session: AsyncSession = Depends(get_session)):
    update_dict = {k: v for k, v in update_data.model_dump().items() if v is not None}
    if not update_dict:
        raise HTTPException(status_code=400, detail="No updates provided")

    listing = (await session.execute(
        select(Listing).where(Listing.id == listing_id).with_for_update()
    )).scalar_one_or_none()
    # Pinned quirk: a no-op update (value unchanged) is treated as "not found"
    if not listing or all(getattr(listing, k) == v for k, v in update_dict.items()):
        raise HTTPException(status_code=404, detail="Listing not found")

    for k, v in update_dict.items():
        setattr(listing, k, v)
    seller_id, title = listing.seller_id, listing.title
    await session.commit()

    await create_notification(
        seller_id,
        "listing_status",
        f"Your listing '{title}' has been {update_data.status}",
        listing_id
    )

    return {"message": f"Listing updated"}

@router.delete("/admin/listings/{listing_id}")
async def admin_delete_listing(listing_id: str, admin: dict = Depends(require_admin),
                               session: AsyncSession = Depends(get_session)):
    # FKs cascade bids/offers/watchlist/sniper_bids and SET NULL transactions/feedback/reports/notifications
    result = await session.execute(delete(Listing).where(Listing.id == listing_id))
    if result.rowcount == 0:
        raise HTTPException(status_code=404, detail="Listing not found")
    await session.commit()

    return {"message": "Listing deleted"}

@router.get("/admin/users")
async def admin_get_users(
    search: Optional[str] = None,
    page: int = 1,
    limit: int = 20,
    admin: dict = Depends(require_admin),
    session: AsyncSession = Depends(get_session)
):
    where = []
    if search:
        esc = search.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        pat = f"%{esc}%"
        where.append(or_(User.email.ilike(pat, escape="\\"), User.full_name.ilike(pat, escape="\\")))

    skip = max((page - 1) * limit, 0)
    rows = (await session.execute(
        select(User).where(*where).order_by(User.created_at.desc(), User.id.desc())
        .offset(skip).limit(max(limit, 0))
    )).scalars().all()

    users = to_dicts(rows, exclude=("password_hash",))
    for doc in users:
        doc["positive_percentage"] = calculate_positive_percentage(doc)

    total = await _count(session, User, *where)
    return {"users": users, "total": total, "page": page}

@router.put("/admin/users/{user_id}")
async def admin_update_user(user_id: str, update_data: UserUpdate, admin: dict = Depends(require_admin),
                            session: AsyncSession = Depends(get_session)):
    update_dict = {k: v for k, v in update_data.model_dump().items() if v is not None}
    if not update_dict:
        raise HTTPException(status_code=400, detail="No updates provided")

    target = (await session.execute(
        select(User).where(User.id == user_id).with_for_update()
    )).scalar_one_or_none()
    # Pinned quirk: nothing actually modified -> "not found"
    if not target or all(getattr(target, k) == v for k, v in update_dict.items()):
        raise HTTPException(status_code=404, detail="User not found")

    for k, v in update_dict.items():
        setattr(target, k, v)
    await session.commit()

    return {"message": "User updated"}

@router.get("/admin/verifications")
async def admin_get_verifications(
    status: str = "pending",
    page: int = 1,
    limit: int = 20,
    admin: dict = Depends(require_admin),
    session: AsyncSession = Depends(get_session)
):
    skip = max((page - 1) * limit, 0)
    rows = (await session.execute(
        select(Verification).where(Verification.status == status)
        .order_by(Verification.created_at.desc(), Verification.id.desc())
        .offset(skip).limit(max(limit, 0))
    )).scalars().all()

    total = await _count(session, Verification, Verification.status == status)
    return {"verifications": to_dicts(rows), "total": total, "page": page}

@router.put("/admin/verifications/{verification_id}")
async def admin_review_verification(
    verification_id: str,
    status: Literal["approved", "rejected"],
    admin: dict = Depends(require_admin),
    session: AsyncSession = Depends(get_session)
):
    verification = await session.get(Verification, verification_id)
    if not verification:
        raise HTTPException(status_code=404, detail="Verification not found")

    verification.status = status
    verification.reviewed_at = datetime.now(timezone.utc)

    user_update = {"verification_status": "verified" if status == "approved" else "unverified"}
    if status == "approved":
        user_update["verification_badge"] = True
    user_id = verification.user_id
    await session.execute(update(User).where(User.id == user_id).values(**user_update))
    await session.commit()

    await create_notification(user_id, "verification", f"Your verification has been {status}")

    return {"message": f"Verification {status}"}

@router.get("/admin/reports")
async def admin_get_reports(
    status: str = "pending",
    page: int = 1,
    limit: int = 20,
    admin: dict = Depends(require_admin),
    session: AsyncSession = Depends(get_session)
):
    skip = max((page - 1) * limit, 0)
    rows = (await session.execute(
        select(Report).where(Report.status == status)
        .order_by(Report.created_at.desc(), Report.id.desc())
        .offset(skip).limit(max(limit, 0))
    )).scalars().all()

    total = await _count(session, Report, Report.status == status)
    return {"reports": to_dicts(rows), "total": total, "page": page}
