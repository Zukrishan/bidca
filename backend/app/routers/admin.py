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

from app.config import logger, JWT_ALGORITHM, get_jwt_secret
from sqlalchemy import select, func, update, delete, or_
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import aliased
from sqlalchemy.ext.asyncio import AsyncSession
from pydantic import BaseModel, Field
from app.pg import get_session
from app.models import User, Listing, Bid, Transaction, Verification, Report, SiteSetting
from app.reputation import reputations
from app.serialize import to_dict, to_dicts
from app.security import hash_password, verify_password, create_access_token, create_refresh_token
from app.deps import get_current_user, get_optional_user, get_verified_user, require_admin
from app.constants import *
from app.schemas import *
from app.realtime import sio, broadcast_bid_update, broadcast_auction_end, send_user_notification, create_notification

router = APIRouter()

# Verification
@router.post("/verification/submit")
async def submit_verification(data: VerificationSubmit, user: dict = Depends(get_verified_user),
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
    total_listings = await _count(session, Listing, Listing.status != "draft")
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
    # Drafts belong to the seller until they submit them: admins never see them.
    where = [Listing.status != "draft"]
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
    reps = await reputations(session, [d["_id"] for d in users])
    for doc in users:
        doc["positive_percentage"] = calculate_positive_percentage(doc)
        rep = reps[doc["_id"]]
        doc.update(verified=rep["verified"], id_checked=rep["id_checked"], tiers=rep["tiers"],
                   completed_transactions=rep["completed_transactions"])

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

REPORT_RESOLUTIONS = {
    "dismiss": ("dismissed", "dismissed"),
    "resolve": ("resolved", "resolved"),
    "remove_listing": ("resolved", "listing_removed"),
    "suspend_seller": ("resolved", "seller_suspended"),
}


@router.get("/admin/reports")
async def admin_get_reports(
    status: Literal["open", "pending", "handled", "all"] = "open",
    page: int = 1,
    limit: int = 20,
    admin: dict = Depends(require_admin),
    session: AsyncSession = Depends(get_session)
):
    # "open" (alias "pending") = not handled yet; "handled" = dismissed or resolved
    where = []
    if status in ("open", "pending"):
        where.append(Report.status == "pending")
    elif status == "handled":
        where.append(Report.status != "pending")

    skip = max((page - 1) * limit, 0)
    handler = aliased(User)
    rows = (await session.execute(
        select(Report, Listing.status, Listing.seller_id, Listing.seller_name, handler.full_name)
        .outerjoin(Listing, Listing.id == Report.listing_id)
        .outerjoin(handler, handler.id == Report.resolved_by)
        .where(*where)
        .order_by(Report.created_at.desc(), Report.id.desc())
        .offset(skip).limit(max(limit, 0))
    )).all()

    reports = []
    for r, listing_status, seller_id, seller_name, handled_by in rows:
        d = to_dict(r)
        d.update(listing_status=listing_status, seller_id=seller_id, seller_name=seller_name,
                 resolved_by_name=handled_by)
        reports.append(d)
    total = await _count(session, Report, *where)
    return {"reports": reports, "total": total, "page": page}


class ReportAction(BaseModel):
    action: Literal["dismiss", "resolve", "remove_listing", "suspend_seller"]
    admin_note: Optional[str] = Field(default=None, max_length=1000)


@router.put("/admin/reports/{report_id}")
async def admin_handle_report(report_id: str, body: ReportAction, admin: dict = Depends(require_admin),
                              session: AsyncSession = Depends(get_session)):
    report = (await session.execute(
        select(Report).where(Report.id == report_id).with_for_update())).scalar_one_or_none()
    if not report:
        raise HTTPException(status_code=404, detail="Report not found")
    if report.status != "pending":
        raise HTTPException(status_code=409, detail="This report has already been handled")

    listing = None
    if report.listing_id:
        listing = (await session.execute(
            select(Listing).where(Listing.id == report.listing_id).with_for_update())).scalar_one_or_none()
    notify = None
    if body.action == "remove_listing":
        if not listing:
            raise HTTPException(status_code=400, detail="This listing no longer exists")
        listing.status = "rejected"
        notify = (listing.seller_id, f"Your listing '{listing.title}' was removed after a report", listing.id)
    elif body.action == "suspend_seller":
        if not listing:
            raise HTTPException(status_code=400, detail="This listing no longer exists, so its seller is unknown")
        seller = (await session.execute(
            select(User).where(User.id == listing.seller_id).with_for_update())).scalar_one()
        if seller.role == "admin":
            raise HTTPException(status_code=400, detail="Admin accounts cannot be suspended")
        seller.is_suspended = True

    report.status, report.resolution = REPORT_RESOLUTIONS[body.action]
    report.admin_note = (body.admin_note or "").strip() or None
    report.resolved_by = admin["_id"]
    report.resolved_at = datetime.now(timezone.utc)
    await session.commit()

    if notify:
        await create_notification(notify[0], "listing_status", notify[1], notify[2])
    return {"message": "Report handled", "status": report.status, "resolution": report.resolution}


# Landing page style: the first screen of the home page, chosen by an admin
LANDING_KEY = "landing_style"
LANDING_DEFAULT = "red"


class LandingUpdate(BaseModel):
    style: Literal["red", "stage", "coast"]


@router.get("/site/landing")
async def get_landing(session: AsyncSession = Depends(get_session)):
    row = await session.get(SiteSetting, LANDING_KEY)
    return {"style": row.value if row else LANDING_DEFAULT}


@router.put("/admin/landing")
async def set_landing(data: LandingUpdate, admin: dict = Depends(require_admin),
                      session: AsyncSession = Depends(get_session)):
    values = {"value": data.style, "updated_by": admin["_id"], "updated_at": datetime.now(timezone.utc)}
    await session.execute(insert(SiteSetting).values(key=LANDING_KEY, **values)
                          .on_conflict_do_update(index_elements=[SiteSetting.key], set_=values))
    await session.commit()
    return {"style": data.style}
