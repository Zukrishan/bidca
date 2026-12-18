"""Account management (profile update, deletion) and the public contact form."""
import re
import secrets
import time
from datetime import datetime, timezone

import json

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy import delete, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import SUPPORT_EMAIL, UPLOAD_DIR
from app.deps import get_current_user
from app.email import send_email
from app.models import (
    Bid, Feedback, Listing, Notification, Offer, Report, SavedSearch, SniperBid, Transaction, User,
    Verification, Watchlist, default_email_prefs,
)
from app.pg import get_session
from app.routers.auth import clear_auth_cookies
from app.schemas import ContactMessage, DeleteAccount, ProfileUpdate
from app.security import hash_password, verify_password
from app.serialize import listing_dict, public_name, to_dict, user_payload

router = APIRouter()

BC_POSTAL_RE = re.compile(r"^V\d[A-Z] ?\d[A-Z]\d$")
DISPLAY_NAME_RE = re.compile(r"^[\w .-]+$")  # letters, numbers, spaces, underscore, dot, hyphen
AVATAR_URL_RE = re.compile(r"^/uploads/listings/[0-9a-f]{32}\.(jpg|png|webp)$")
AVATAR_MAX_BYTES = 5 * 1024 * 1024
EXCHANGE_METHODS = ("cash_pickup", "etransfer", "meet_public")


@router.put("/users/me")
async def update_me(body: ProfileUpdate, user: dict = Depends(get_current_user),
                    session: AsyncSession = Depends(get_session)):
    row = await session.get(User, user["_id"])
    if body.full_name is not None:
        name = body.full_name.strip()
        if not name:
            raise HTTPException(status_code=400, detail="Full name is required")
        if len(name) > 100:
            raise HTTPException(status_code=400, detail="Full name must be at most 100 characters")
        row.full_name = name
    if body.city is not None:
        city = body.city.strip()
        if len(city) > 80:
            raise HTTPException(status_code=400, detail="City must be at most 80 characters")
        row.city = city or None
    if body.postal_code is not None:
        raw = body.postal_code.strip().upper()
        if not BC_POSTAL_RE.match(raw):
            raise HTTPException(status_code=400, detail="Enter a valid British Columbia postal code (e.g. V6B 1A1)")
        compact = raw.replace(" ", "")
        row.postal_code = f"{compact[:3]} {compact[3:]}"
    if body.display_name is not None:
        dn = " ".join(body.display_name.split())
        if not dn:
            row.display_name = None
        else:
            if not 2 <= len(dn) <= 30:
                raise HTTPException(status_code=400, detail="Display name must be 2 to 30 characters")
            if not DISPLAY_NAME_RE.match(dn):
                raise HTTPException(status_code=400,
                                    detail="Display name can only use letters, numbers, spaces, dots, underscores and hyphens")
            row.display_name = dn
    if body.avatar_url is not None:
        url = body.avatar_url.strip()
        if not url:
            row.avatar_url = None
        else:
            if not AVATAR_URL_RE.match(url):
                raise HTTPException(status_code=400, detail="Profile picture must be a JPG, PNG or WEBP image you uploaded")
            f = UPLOAD_DIR / "public" / "listings" / url.rsplit("/", 1)[1]
            if not f.is_file():
                raise HTTPException(status_code=400, detail="That image was not found. Upload it again.")
            if f.stat().st_size > AVATAR_MAX_BYTES:
                raise HTTPException(status_code=400, detail="Profile picture is too large (max 5 MB)")
            row.avatar_url = url
    if body.preferred_exchange is not None:
        bad = [m for m in body.preferred_exchange if m not in EXCHANGE_METHODS]
        if bad:
            raise HTTPException(status_code=400, detail="Choose from cash on pickup, Interac e-Transfer or meet in a public place")
        row.preferred_exchange = list(dict.fromkeys(body.preferred_exchange))
    if body.email_prefs is not None:
        prefs = {**default_email_prefs(), **(row.email_prefs or {})}
        prefs.update(body.email_prefs.model_dump(exclude_none=True))
        row.email_prefs = prefs
    if body.full_name is not None or body.city is not None or body.display_name is not None:
        await session.execute(
            update(Listing).where(Listing.seller_id == row.id)
            .values(seller_name=public_name(row), seller_city=row.city))
    await session.commit()
    await session.refresh(row)
    return user_payload(row)


@router.post("/account/onboarding-complete")
async def onboarding_complete(user: dict = Depends(get_current_user), session: AsyncSession = Depends(get_session)):
    row = await session.get(User, user["_id"])
    if row.onboarding_completed_at is None:
        row.onboarding_completed_at = datetime.now(timezone.utc)
        await session.commit()
    return {"onboarding_completed": True, "onboarding_completed_at": row.onboarding_completed_at.isoformat()}


@router.get("/account/export")
async def export_my_data(user: dict = Depends(get_current_user), session: AsyncSession = Depends(get_session)):
    """BC PIPA right of access: everything BidCa holds about the signed-in user, as one JSON download.
    Every query is scoped to this user. Never includes the password hash, tokens, ID document links
    or other people's private details."""
    uid = user["_id"]
    row = await session.get(User, uid)

    async def rows(model, *where, order=None):
        q = select(model).where(*where)
        if order is not None:
            q = q.order_by(order)
        return (await session.execute(q)).scalars().all()

    listings = []
    for l in await rows(Listing, Listing.seller_id == uid, order=Listing.created_at):
        d = listing_dict(l, user)
        if l.highest_bidder_id != uid:  # another bidder's identity and maximum are theirs
            d["highest_bidder_id"] = d["highest_bidder_name"] = d["highest_bidder_max_bid"] = None
        if l.winner_id not in (None, uid):
            d["winner_id"] = None
        listings.append(d)

    names = {}

    async def name_of(other_id):
        if other_id not in names:
            other = await session.get(User, other_id)
            names[other_id] = public_name(other) if other else None
        return names[other_id]

    transactions = []
    for t in await rows(Transaction, or_(Transaction.buyer_id == uid, Transaction.seller_id == uid),
                        order=Transaction.created_at):
        d = to_dict(t)
        d["role"] = "buyer" if t.buyer_id == uid else "seller"
        other = t.seller_id if t.buyer_id == uid else t.buyer_id
        d["buyer_id"] = uid if t.buyer_id == uid else None
        d["seller_id"] = uid if t.seller_id == uid else None
        d["other_party_name"] = await name_of(other)
        transactions.append(d)

    feedback_given = []
    for f in await rows(Feedback, Feedback.from_user_id == uid, order=Feedback.created_at):
        d = to_dict(f)
        d["to_user_name"] = await name_of(f.to_user_id)
        d.pop("to_user_id", None)
        feedback_given.append(d)
    feedback_received = []
    for f in await rows(Feedback, Feedback.to_user_id == uid, order=Feedback.created_at):
        d = to_dict(f)
        d.pop("from_user_id", None)
        feedback_received.append(d)

    verifications = [
        {"status": v.status, "submitted_at": v.created_at.isoformat(),
         "reviewed_at": v.reviewed_at.isoformat() if v.reviewed_at else None}  # document links are not included
        for v in await rows(Verification, Verification.user_id == uid, order=Verification.created_at)
    ]
    reports = [
        {"_id": r.id, "listing_id": r.listing_id, "listing_title": r.listing_title, "reason": r.reason,
         "description": r.description, "status": r.status, "created_at": r.created_at.isoformat()}
        for r in await rows(Report, Report.reporter_id == uid, order=Report.created_at)
    ]

    profile = user_payload(row)
    data = {
        "exported_at": datetime.now(timezone.utc).isoformat(),
        "about": "Everything BidCa holds about your account. Passwords, sign-in tokens and ID document files are not included.",
        "profile": profile,
        "consent": {
            "age_confirmed_at": profile.get("age_confirmed_at"),
            "terms_accepted_at": profile.get("terms_accepted_at"),
            "email_verified_at": profile.get("email_verified_at"),
        },
        "verification": {"status": row.verification_status, "badge": row.verification_badge, "submissions": verifications},
        "listings": listings,
        "bids": to_dicts_safe(await rows(Bid, Bid.bidder_id == uid, order=Bid.created_at)),
        "offers": to_dicts_safe(await rows(Offer, Offer.buyer_id == uid, order=Offer.created_at)),
        "snipes": to_dicts_safe(await rows(SniperBid, SniperBid.user_id == uid, order=SniperBid.created_at)),
        "transactions": transactions,
        "feedback_given": feedback_given,
        "feedback_received": feedback_received,
        "watchlist": to_dicts_safe(await rows(Watchlist, Watchlist.user_id == uid, order=Watchlist.created_at)),
        "saved_searches": to_dicts_safe(await rows(SavedSearch, SavedSearch.user_id == uid, order=SavedSearch.created_at)),
        "notifications": to_dicts_safe(await rows(Notification, Notification.user_id == uid, order=Notification.created_at)),
        "reports_filed": reports,
    }
    return Response(
        content=json.dumps(data, indent=2, default=str),
        media_type="application/json",
        headers={"Content-Disposition": 'attachment; filename="bidca-my-data.json"', "Cache-Control": "no-store"},
    )


def to_dicts_safe(objs):
    return [to_dict(o) for o in objs]


@router.delete("/users/me")
async def delete_me(body: DeleteAccount, response: Response, user: dict = Depends(get_current_user),
                    session: AsyncSession = Depends(get_session)):
    row = await session.get(User, user["_id"])
    if not verify_password(body.password, row.password_hash):
        raise HTTPException(status_code=401, detail="Incorrect password")
    if row.role == "admin":
        raise HTTPException(status_code=400, detail="Admin accounts cannot be deleted")

    active_listings = (await session.execute(
        select(Listing.id).where(Listing.seller_id == row.id, Listing.status == "active").limit(1))).first()
    if active_listings:
        raise HTTPException(status_code=400, detail="You have active listings. End them before deleting your account.")
    leading = (await session.execute(
        select(Listing.id).where(Listing.highest_bidder_id == row.id, Listing.status == "active").limit(1))).first()
    if leading:
        raise HTTPException(status_code=400, detail="You are the highest bidder on an active auction. "
                                                    "Wait for it to end before deleting your account.")

    row.email = f"deleted+{row.id}@bidca.invalid"
    row.full_name = "Deleted user"
    row.city = None
    row.postal_code = None
    row.display_name = None
    row.avatar_url = None
    row.preferred_exchange = []
    row.password_hash = hash_password(secrets.token_urlsafe(32))  # nobody knows the secret
    row.deleted_at = datetime.now(timezone.utc)
    await session.execute(
        update(SniperBid).where(SniperBid.user_id == row.id, SniperBid.status == "pending")
        .values(status="cancelled"))
    await session.execute(delete(SavedSearch).where(SavedSearch.user_id == row.id))
    # BC PIPA: destroy what is no longer needed. ID documents go, and the name copied onto old bids, offers,
    # ratings and listings is replaced.
    for (url,) in (await session.execute(
            select(Verification.government_id_url).where(Verification.user_id == row.id).union_all(
                select(Verification.selfie_url).where(Verification.user_id == row.id)))).all():
        name = (url or "").rsplit("/", 1)[-1]
        if name and name.replace(".", "").isalnum():
            (UPLOAD_DIR / "private" / "verification" / name).unlink(missing_ok=True)
    await session.execute(delete(Verification).where(Verification.user_id == row.id))
    await session.execute(update(Bid).where(Bid.bidder_id == row.id).values(bidder_name="Deleted user"))
    await session.execute(update(Offer).where(Offer.buyer_id == row.id).values(buyer_name="Deleted user"))
    await session.execute(update(Feedback).where(Feedback.from_user_id == row.id).values(from_user_name="Deleted user"))
    await session.execute(update(Listing).where(Listing.seller_id == row.id).values(seller_name="Deleted user", seller_city=None))
    await session.execute(update(Listing).where(Listing.highest_bidder_id == row.id).values(highest_bidder_name="Deleted user"))
    await session.execute(update(Report).where(Report.reporter_id == row.id).values(reporter_email=None))
    watched = (await session.execute(
        delete(Watchlist).where(Watchlist.user_id == row.id).returning(Watchlist.listing_id))).scalars().all()
    if watched:
        await session.execute(
            update(Listing).where(Listing.id.in_(watched)).values(watchers_count=Listing.watchers_count - 1))
    await session.commit()

    clear_auth_cookies(response)
    return {"message": "Account deleted"}


# Contact form (in-memory per-IP rate limit)
CONTACT_MAX_PER_HOUR = 5
_contact_hits: dict = {}


def _client_ip(request: Request) -> str:
    # Last X-Forwarded-For entry is the one appended by our own reverse proxy.
    fwd = request.headers.get("x-forwarded-for")
    if fwd:
        return fwd.split(",")[-1].strip()
    return request.client.host if request.client else "unknown"


def _contact_allowed(ip: str) -> bool:
    now = time.monotonic()
    hits = [t for t in _contact_hits.get(ip, []) if now - t < 3600]
    if len(hits) >= CONTACT_MAX_PER_HOUR:
        _contact_hits[ip] = hits
        return False
    hits.append(now)
    _contact_hits[ip] = hits
    if len(_contact_hits) > 10000:  # bound memory
        for k in [k for k, v in _contact_hits.items() if not v or now - v[-1] >= 3600]:
            del _contact_hits[k]
    return True


@router.post("/contact")
async def contact(body: ContactMessage, request: Request):
    if not _contact_allowed(_client_ip(request)):
        raise HTTPException(status_code=429, detail="Too many messages. Please try again later.")
    name = " ".join(body.name.split())
    if not name:
        raise HTTPException(status_code=400, detail="Name is required")
    text = f"From: {name} <{body.email}>\nTopic: {body.topic}\n\n{body.message}"
    await send_email(SUPPORT_EMAIL, f"[BidCa contact: {body.topic}] from {name}", text, reply_to=body.email)
    return {"message": "Thanks — we'll reply within 2 business days."}
