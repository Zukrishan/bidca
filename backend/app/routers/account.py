"""Account management (profile update, deletion) and the public contact form."""
import re
import secrets
import time
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy import delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import SUPPORT_EMAIL
from app.deps import get_current_user
from app.email import send_email
from app.models import Listing, SavedSearch, SniperBid, User, Watchlist, default_email_prefs
from app.pg import get_session
from app.schemas import ContactMessage, DeleteAccount, ProfileUpdate
from app.security import hash_password, verify_password
from app.serialize import to_dict

router = APIRouter()

BC_POSTAL_RE = re.compile(r"^V\d[A-Z] ?\d[A-Z]\d$")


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
    if body.email_prefs is not None:
        prefs = {**default_email_prefs(), **(row.email_prefs or {})}
        prefs.update(body.email_prefs.model_dump(exclude_none=True))
        row.email_prefs = prefs
    if body.full_name is not None or body.city is not None:
        await session.execute(
            update(Listing).where(Listing.seller_id == row.id)
            .values(seller_name=row.full_name, seller_city=row.city))
    await session.commit()
    await session.refresh(row)
    return to_dict(row, exclude=("password_hash",))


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
    row.password_hash = hash_password(secrets.token_urlsafe(32))  # nobody knows the secret
    row.deleted_at = datetime.now(timezone.utc)
    await session.execute(
        update(SniperBid).where(SniperBid.user_id == row.id, SniperBid.status == "pending")
        .values(status="cancelled"))
    await session.execute(delete(SavedSearch).where(SavedSearch.user_id == row.id))
    watched = (await session.execute(
        delete(Watchlist).where(Watchlist.user_id == row.id).returning(Watchlist.listing_id))).scalars().all()
    if watched:
        await session.execute(
            update(Listing).where(Listing.id.in_(watched)).values(watchers_count=Listing.watchers_count - 1))
    await session.commit()

    response.delete_cookie("access_token", path="/")
    response.delete_cookie("refresh_token", path="/")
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
