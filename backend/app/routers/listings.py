from fastapi import APIRouter, HTTPException, Request, Depends
from typing import Optional
from datetime import datetime, timezone, timedelta
from difflib import SequenceMatcher
from zoneinfo import ZoneInfo
import math
import re

from sqlalchemy import select, update, delete, func, or_
from sqlalchemy.ext.asyncio import AsyncSession

from app.pg import get_session
from app.models import Listing, Bid, Watchlist, User, Report
from app.serialize import to_dict, to_dicts, listing_dict, mask_name
from app.deps import get_current_user, get_optional_user, get_verified_user
from app.serialize import public_name
from app.constants import (
    calculate_positive_percentage, get_bid_increment, CATEGORIES, EXCHANGE_METHODS, LISTING_TITLE_MAX,
    LISTING_DESCRIPTION_MAX, LISTING_MAX_IMAGES, listing_monthly_limit, all_category_fields, validate_attributes,
)
from app.schemas import AuctionCreate, DraftCreate, DuplicateCheck, ReportCreate, ListingEdit
from app.reputation import reputation

router = APIRouter()

VANCOUVER = ZoneInfo("America/Vancouver")
DUPLICATE_STATUSES = ("pending", "active")


def _like(q: str) -> str:
    esc = q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{esc}%"


def _public(d: dict) -> dict:
    """Public payloads never carry the duplicate flag (admins and the seller see it on their own endpoints)."""
    d.pop("duplicate_of", None)
    return d


def _bad(msg: str):
    raise HTTPException(status_code=400, detail=msg)


# ---------------------------------------------------------------------------
# Reference data for the sell form
# ---------------------------------------------------------------------------
@router.get("/categories/fields")
async def get_category_fields():
    """Category-specific fields (stored in listing.attributes) and the exchange methods sellers can offer."""
    return {
        "fields": all_category_fields(),
        "exchange_methods": [{"value": k, "label": v} for k, v in EXCHANGE_METHODS.items()],
        "limits": {"title": LISTING_TITLE_MAX, "description": LISTING_DESCRIPTION_MAX, "images": LISTING_MAX_IMAGES},
    }


# ---------------------------------------------------------------------------
# Monthly listing limit (calendar month, America/Vancouver, counted by submitted_at)
# ---------------------------------------------------------------------------
def _month_bounds(now: Optional[datetime] = None):
    local = (now or datetime.now(timezone.utc)).astimezone(VANCOUVER)
    start = local.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    nxt = start.replace(year=start.year + 1, month=1) if start.month == 12 else start.replace(month=start.month + 1)
    return start.astimezone(timezone.utc), nxt.astimezone(timezone.utc), nxt


def _fmt_date(d: datetime) -> str:
    return f"{d.strftime('%B')} {d.day}, {d.year}"


async def _month_count(session: AsyncSession, user_id: str) -> int:
    start, end, _ = _month_bounds()
    return (await session.execute(
        select(func.count()).select_from(Listing)
        .where(Listing.seller_id == user_id, Listing.submitted_at >= start, Listing.submitted_at < end)
    )).scalar_one()


async def _check_quota(session: AsyncSession, user: dict):
    """Raise 429 when the seller has used their listings for the month. Admins are exempt.
    Locks the user row so two simultaneous submits can't both squeeze under the limit."""
    if user.get("role") == "admin":
        return
    await session.execute(select(User.id).where(User.id == user["_id"]).with_for_update())
    limit = listing_monthly_limit()
    if await _month_count(session, user["_id"]) >= limit:
        _, _, nxt = _month_bounds()
        await session.rollback()
        raise HTTPException(
            status_code=429,
            detail=f"You've reached your limit of {limit} listings this month. You can list again on {_fmt_date(nxt)}.")


@router.get("/listings/me/quota")
async def get_my_quota(user: dict = Depends(get_current_user), session: AsyncSession = Depends(get_session)):
    used = await _month_count(session, user["_id"])
    _, _, nxt = _month_bounds()
    exempt = user.get("role") == "admin"
    limit = listing_monthly_limit()
    return {
        "used": used,
        "limit": None if exempt else limit,
        "remaining": None if exempt else max(limit - used, 0),
        "exempt": exempt,
        "resets_at": nxt.astimezone(timezone.utc).isoformat(),
        "resets_on": _fmt_date(nxt),
    }


# ---------------------------------------------------------------------------
# Duplicate detection (same seller's pending and active listings)
# ---------------------------------------------------------------------------
def _norm_title(t: str) -> str:
    return " ".join(re.sub(r"[\W_]+", " ", (t or "").casefold()).split())


async def _find_duplicate(session: AsyncSession, seller_id: str, title: str, images: list,
                          exclude_id: Optional[str] = None):
    """Return (listing_row, reason) for the first near-identical listing, else (None, None)."""
    conds = [Listing.seller_id == seller_id, Listing.status.in_(DUPLICATE_STATUSES)]
    if exclude_id:
        conds.append(Listing.id != exclude_id)
    rows = (await session.execute(
        select(Listing.id, Listing.title, Listing.images, Listing.status).where(*conds)
        .order_by(Listing.created_at.desc())
    )).all()
    nt = _norm_title(title)
    mine = {i for i in (images or []) if isinstance(i, str) and i}
    for r in rows:
        other = _norm_title(r.title)
        if nt and other and (nt == other or SequenceMatcher(None, nt, other).ratio() >= 0.9):
            return r, "title"
        if mine and mine & set(r.images or []):
            return r, "image"
    return None, None


@router.post("/listings/duplicate-check")
async def duplicate_check(body: DuplicateCheck, user: dict = Depends(get_current_user),
                          session: AsyncSession = Depends(get_session)):
    row, reason = await _find_duplicate(session, user["_id"], body.title, body.images, body.exclude_id)
    if not row:
        return {"duplicate": False, "match": None}
    return {"duplicate": True, "match": {
        "_id": row.id, "title": row.title, "status": row.status, "reason": reason,
        "image": (row.images or [None])[0],
    }}


# ---------------------------------------------------------------------------
# Validation
# ---------------------------------------------------------------------------
def _clean_exchange(methods, *, required: bool) -> list:
    if methods is None:
        methods = []
    if not isinstance(methods, list):
        _bad("Choose how you'd like to exchange the item")
    out = []
    for m in methods:
        if m not in EXCHANGE_METHODS:
            _bad(f"Unknown exchange method: {m}")
        if m not in out:
            out.append(m)
    if required and not out:
        _bad("Choose at least one way to exchange: cash on pickup, Interac e-Transfer or meet in a public place")
    return out


def _clean_images(images) -> list:
    images = images or []
    if not all(isinstance(i, str) and i.strip() for i in images):
        _bad("Photos must be uploaded images")
    if len(images) > LISTING_MAX_IMAGES:
        _bad(f"You can add up to {LISTING_MAX_IMAGES} photos")
    return list(images)


def _clean_attrs(category: str, attrs, *, require: bool) -> dict:
    if not category:
        if attrs:
            _bad("Choose a category before adding item details")
        return {}
    try:
        return validate_attributes(category, attrs, require=require)
    except ValueError as e:
        _bad(str(e))


def _clean_title(title) -> str:
    title = (title or "").strip()
    if not title:
        _bad("Add a title")
    if len(title) > LISTING_TITLE_MAX:
        _bad(f"The title must be {LISTING_TITLE_MAX} characters or fewer")
    return title


def _clean_description(desc, *, required: bool) -> str:
    desc = (desc or "").strip()
    if required and not desc:
        _bad("Add a description")
    if len(desc) > LISTING_DESCRIPTION_MAX:
        _bad(f"The description must be {LISTING_DESCRIPTION_MAX} characters or fewer")
    return desc


def _clean_full(*, title, category, subcategory, description, city, images, exchange_methods, attributes) -> dict:
    """Everything a submitted (non-draft) listing must have. Raises 400 with a plain message."""
    out = {"title": _clean_title(title)}
    if category not in CATEGORIES:
        _bad("Choose a category")
    out["category"] = category
    if subcategory and subcategory not in CATEGORIES[category]:
        _bad("Invalid subcategory")
    out["subcategory"] = subcategory or None
    out["description"] = _clean_description(description, required=True)
    if not (city or "").strip():
        _bad("Choose the city where the item is")
    out["city"] = city.strip()
    out["images"] = _clean_images(images)
    out["exchange_methods"] = _clean_exchange(exchange_methods, required=True)
    out["attributes"] = _clean_attrs(category, attributes, require=True)
    return out


def _normalize_pricing(listing_type: str, starting, reserve, bin_price):
    """Fixed price: the price is buy_it_now_price, starting_bid mirrors it and there is no reserve."""
    if listing_type == "fixed_price":
        price = bin_price or starting
        if not price or price <= 0:
            _bad("Fixed-price listings need a price")
        return price, None, price
    if not starting or starting <= 0:
        _bad("Enter a starting bid")
    if reserve and reserve < starting:
        _bad("Reserve price must be higher than starting bid")
    if bin_price and bin_price <= starting:
        _bad("Buy It Now price must be higher than starting bid")
    return starting, reserve, bin_price


async def _seller_snapshot(session: AsyncSession, user: dict) -> dict:
    return dict(
        seller_name=public_name(user),
        seller_city=user["city"],
        seller_verified=(await reputation(session, user["_id"]))["verified"],  # computed: 2+ completed transactions
        seller_rating=user.get("seller_rating", 0),
        seller_total_ratings=user.get("total_ratings", 0),
        seller_positive_pct=calculate_positive_percentage(user),
    )


# Listings/Auctions
@router.post("/listings", status_code=201)
async def create_listing(listing: AuctionCreate, user: dict = Depends(get_verified_user),
                         session: AsyncSession = Depends(get_session)):
    clean = _clean_full(title=listing.title, category=listing.category, subcategory=listing.subcategory,
                        description=listing.description, city=listing.city, images=listing.images,
                        exchange_methods=listing.exchange_methods, attributes=listing.attributes)
    listing.starting_bid, listing.reserve_price, listing.buy_it_now_price = _normalize_pricing(
        listing.listing_type, listing.starting_bid, listing.reserve_price, listing.buy_it_now_price)

    await _check_quota(session, user)
    dup, _reason = await _find_duplicate(session, user["_id"], clean["title"], clean["images"])

    now = datetime.now(timezone.utc)
    obj = Listing(
        title=clean["title"],
        category=clean["category"],
        subcategory=clean["subcategory"],
        description=clean["description"],
        city=clean["city"],
        province=listing.province,
        images=clean["images"],
        exchange_methods=clean["exchange_methods"],
        attributes=clean["attributes"],
        condition=listing.condition,
        listing_type=listing.listing_type,
        starting_bid=listing.starting_bid,
        current_bid=listing.starting_bid,
        reserve_price=listing.reserve_price,
        reserve_met=False if listing.reserve_price else True,
        buy_it_now_price=listing.buy_it_now_price,
        accepts_best_offer=listing.accepts_best_offer,
        duration_days=listing.duration_days,
        start_time=now,
        end_time=now + timedelta(days=listing.duration_days),
        seller_id=user["_id"],
        **(await _seller_snapshot(session, user)),
        bid_count=0,
        bid_increment=get_bid_increment(listing.starting_bid),
        status="pending",
        submitted_at=now,
        duplicate_of=dup.id if dup else None,
        watchers_count=0,
        views_count=0,
        created_at=now,
    )
    session.add(obj)
    await session.commit()
    await session.refresh(obj)
    return to_dict(obj)


# Drafts
def _lenient(data: dict, category: str) -> dict:
    """Validate the parts of a draft that were supplied, without requiring anything beyond the title."""
    if "title" in data:
        data["title"] = _clean_title(data["title"])
    if "description" in data:
        data["description"] = _clean_description(data["description"], required=False)
    if "images" in data:
        data["images"] = _clean_images(data["images"])
    if "exchange_methods" in data:
        data["exchange_methods"] = _clean_exchange(data["exchange_methods"], required=False)
    if "subcategory" in data and data["subcategory"] and data["subcategory"] not in CATEGORIES.get(category, []):
        _bad("Invalid subcategory")
    for k in ("starting_bid", "reserve_price", "buy_it_now_price"):
        if data.get(k) is not None and data[k] < 0:
            _bad("Prices can't be negative")
    return data


@router.post("/listings/draft", status_code=201)
async def create_draft(body: DraftCreate, user: dict = Depends(get_current_user),
                       session: AsyncSession = Depends(get_session)):
    data = body.model_dump(exclude_unset=True)
    category = data.get("category") or ""
    if category and category not in CATEGORIES:
        _bad("Invalid category")
    data = _lenient(data, category)
    attrs = _clean_attrs(category, data.get("attributes"), require=False)
    start = data.get("starting_bid") or 0
    duration = data.get("duration_days") or 7
    obj = Listing(
        title=data["title"],
        category=category,
        subcategory=data.get("subcategory") or None,
        description=data.get("description") or "",
        city=data.get("city") or None,
        province="British Columbia",
        images=data.get("images", []),
        exchange_methods=data.get("exchange_methods", []),
        attributes=attrs,
        condition=data.get("condition") or "good",
        listing_type=data.get("listing_type") or "auction",
        starting_bid=start,
        current_bid=start,
        reserve_price=data.get("reserve_price"),
        reserve_met=not data.get("reserve_price"),
        buy_it_now_price=data.get("buy_it_now_price"),
        accepts_best_offer=bool(data.get("accepts_best_offer")),
        duration_days=duration,
        seller_id=user["_id"],
        **(await _seller_snapshot(session, user)),
        bid_count=0,
        status="draft",
        submitted_at=None,
        watchers_count=0,
        views_count=0,
    )
    session.add(obj)
    await session.commit()
    await session.refresh(obj)
    return to_dict(obj)


async def _load_owned(session: AsyncSession, listing_id: str, user: dict) -> Listing:
    """Row-locked listing fetch; 404 unknown, 403 for non-owner non-admin."""
    obj = (await session.execute(
        select(Listing).where(Listing.id == listing_id).with_for_update()
    )).scalar_one_or_none()
    if not obj:
        raise HTTPException(status_code=404, detail="Listing not found")
    if obj.seller_id != user["_id"] and user.get("role") != "admin":
        raise HTTPException(status_code=403, detail="Not your listing")
    return obj


@router.post("/listings/{listing_id}/submit")
async def submit_draft(listing_id: str, user: dict = Depends(get_verified_user),
                       session: AsyncSession = Depends(get_session)):
    """Turn a draft into a real listing: full validation, monthly limit, duplicate check, then 'pending'."""
    try:
        obj = await _load_owned(session, listing_id, user)
        if obj.seller_id != user["_id"]:
            raise HTTPException(status_code=403, detail="Not your listing")
        if obj.status != "draft":
            _bad("Only drafts can be submitted")
        clean = _clean_full(title=obj.title, category=obj.category, subcategory=obj.subcategory,
                            description=obj.description, city=obj.city, images=obj.images,
                            exchange_methods=obj.exchange_methods, attributes=obj.attributes)
        starting, reserve, bin_price = _normalize_pricing(
            obj.listing_type,
            float(obj.starting_bid) if obj.starting_bid is not None else None,
            float(obj.reserve_price) if obj.reserve_price is not None else None,
            float(obj.buy_it_now_price) if obj.buy_it_now_price is not None else None)
        await _check_quota(session, user)
    except HTTPException:
        await session.rollback()
        raise
    dup, _reason = await _find_duplicate(session, user["_id"], clean["title"], clean["images"], obj.id)

    now = datetime.now(timezone.utc)
    for k, v in clean.items():
        setattr(obj, k, v)
    obj.starting_bid, obj.current_bid, obj.buy_it_now_price = starting, starting, bin_price
    obj.reserve_price = reserve
    obj.reserve_met = False if reserve else True
    obj.bid_increment = get_bid_increment(starting)
    obj.duration_days = obj.duration_days or 7
    obj.start_time = now
    obj.end_time = now + timedelta(days=obj.duration_days)
    for k, v in (await _seller_snapshot(session, user)).items():
        setattr(obj, k, v)
    obj.status = "pending"
    obj.submitted_at = now
    obj.duplicate_of = dup.id if dup else None
    await session.commit()
    await session.refresh(obj)
    return to_dict(obj)


@router.delete("/listings/{listing_id}")
async def delete_draft(listing_id: str, user: dict = Depends(get_current_user),
                       session: AsyncSession = Depends(get_session)):
    try:
        obj = await _load_owned(session, listing_id, user)
        if obj.seller_id != user["_id"]:
            raise HTTPException(status_code=403, detail="Not your listing")
        if obj.status != "draft":
            _bad("Only drafts can be deleted")
    except HTTPException:
        await session.rollback()
        raise
    await session.execute(delete(Listing).where(Listing.id == listing_id))
    await session.commit()
    return {"message": "Draft deleted"}


@router.put("/listings/{listing_id}")
async def edit_listing(listing_id: str, edit: ListingEdit, user: dict = Depends(get_current_user),
                       session: AsyncSession = Depends(get_session)):
    try:
        obj = await _load_owned(session, listing_id, user)
    except HTTPException:
        await session.rollback()
        raise

    async def fail(code: int, msg: str):
        await session.rollback()
        raise HTTPException(status_code=code, detail=msg)

    if obj.status not in ("draft", "pending", "active", "rejected"):
        await fail(400, "This listing can no longer be edited")
    is_draft = obj.status == "draft"

    data = edit.model_dump(exclude_unset=True)

    # Locked fields once bids exist (only a different value counts)
    locked = ("starting_bid", "reserve_price", "buy_it_now_price", "listing_type", "duration_days")
    if (obj.bid_count or 0) > 0:
        for k in locked:
            if k in data:
                cur = getattr(obj, k)
                new = data[k]
                same = (cur is None and new is None) or (
                    cur is not None and new is not None
                    and (float(cur) == float(new) if k != "listing_type" else cur == new))
                if not same:
                    await fail(400, "Pricing and format can't change once bids exist")

    # Category / subcategory validation
    if data.get("subcategory") == "":
        data["subcategory"] = None
    category = data.get("category", obj.category)
    if "category" in data and not (is_draft and not category) and category not in CATEGORIES:
        await fail(400, "Invalid category")
    if data.get("subcategory") is not None and data["subcategory"] not in CATEGORIES.get(category, []):
        await fail(400, "Invalid subcategory")
    category_changed = "category" in data and category != obj.category
    if "category" in data and "subcategory" not in data and obj.subcategory not in CATEGORIES.get(category, []):
        data["subcategory"] = None
    for k in ("title", "description", "category", "city", "condition", "starting_bid", "listing_type",
              "duration_days", "images", "accepts_best_offer", "exchange_methods", "attributes"):
        if k in data and data[k] is None:
            await fail(400, f"{k} cannot be null")

    # Content rules shared with create (exchange methods, item details, lengths)
    try:
        if "title" in data:
            data["title"] = _clean_title(data["title"])
        if "description" in data:
            data["description"] = _clean_description(data["description"], required=not is_draft)
        if "images" in data:
            data["images"] = _clean_images(data["images"])
        if "exchange_methods" in data:
            data["exchange_methods"] = _clean_exchange(data["exchange_methods"], required=not is_draft)
        if "attributes" in data or category_changed:
            attrs = data.get("attributes") if "attributes" in data else {}
            data["attributes"] = _clean_attrs(category, attrs, require=not is_draft)
        if is_draft:
            _lenient({k: v for k, v in data.items() if k in ("starting_bid", "reserve_price", "buy_it_now_price")}, category)
        elif "city" in data and not data["city"].strip():
            _bad("Choose the city where the item is")
    except HTTPException:
        await session.rollback()
        raise

    # Same price validations as create (drafts are checked when submitted)
    starting = data.get("starting_bid", float(obj.starting_bid))
    reserve = data["reserve_price"] if "reserve_price" in data else (
        float(obj.reserve_price) if obj.reserve_price is not None else None)
    bin_price = data["buy_it_now_price"] if "buy_it_now_price" in data else (
        float(obj.buy_it_now_price) if obj.buy_it_now_price is not None else None)
    if not is_draft:
        if reserve and reserve < starting:
            await fail(400, "Reserve price must be higher than starting bid")
        fixed = data.get("listing_type", obj.listing_type) == "fixed_price"
        if fixed:
            price = data.get("buy_it_now_price") or data.get("starting_bid") or bin_price or starting
            if not price or price <= 0:
                await fail(400, "Fixed-price listings need a price")
            if any(k in data for k in ("starting_bid", "buy_it_now_price", "listing_type")):
                data["starting_bid"] = data["buy_it_now_price"] = price
            if reserve:
                data["reserve_price"] = None
        elif bin_price and bin_price <= starting:
            await fail(400, "Buy It Now price must be higher than starting bid")

    content_changed = any(k in data and data[k] != getattr(obj, k)
                          for k in ("title", "description", "images", "category"))
    now = datetime.now(timezone.utc)
    prior_status = obj.status
    no_bids = (obj.bid_count or 0) == 0

    for k, v in data.items():
        if k in locked and not no_bids:
            continue
        setattr(obj, k, v)

    if no_bids:
        if "starting_bid" in data and data["starting_bid"] != float(obj.current_bid):
            obj.current_bid = data["starting_bid"]
            obj.bid_increment = get_bid_increment(data["starting_bid"])
        if "reserve_price" in data:
            obj.reserve_met = False if obj.reserve_price else True
        if "duration_days" in data and not is_draft:
            if prior_status == "active":
                obj.end_time = obj.start_time + timedelta(days=obj.duration_days)
            else:
                obj.end_time = now + timedelta(days=obj.duration_days)

    requires_reapproval = False
    if prior_status == "rejected" or (prior_status == "active" and content_changed):
        obj.status = "pending"
        requires_reapproval = True

    await session.commit()
    await session.refresh(obj)
    result = to_dict(obj)
    result["requires_reapproval"] = requires_reapproval
    return result


@router.post("/listings/{listing_id}/end")
async def end_listing_early(listing_id: str, user: dict = Depends(get_current_user),
                            session: AsyncSession = Depends(get_session)):
    try:
        obj = await _load_owned(session, listing_id, user)
    except HTTPException:
        await session.rollback()
        raise
    if obj.status != "active":
        await session.rollback()
        raise HTTPException(status_code=400, detail="Only active listings can be ended early")
    if (obj.bid_count or 0) > 0:
        await session.rollback()
        raise HTTPException(status_code=400, detail="Listings with bids can't be ended early")
    obj.status = "unsold"
    obj.end_time = datetime.now(timezone.utc)
    await session.commit()
    await session.refresh(obj)
    return to_dict(obj)


@router.get("/listings")
async def get_listings(
    q: Optional[str] = None,
    category: Optional[str] = None,
    subcategory: Optional[str] = None,
    condition: Optional[str] = None,
    province: Optional[str] = None,
    city: Optional[str] = None,
    min_price: Optional[float] = None,
    max_price: Optional[float] = None,
    listing_type: Optional[str] = None,
    seller_rating: Optional[float] = None,
    seller_id: Optional[str] = None,
    status: str = "active",
    sort: str = "ending_soonest",
    page: int = 1,
    limit: int = 24,
    session: AsyncSession = Depends(get_session),
):
    # limit/page < 1 used to crash (ZeroDivisionError / negative skip): now a 400
    if limit < 1 or page < 1:
        raise HTTPException(status_code=400, detail="page and limit must be at least 1")

    # Drafts are private to their seller: they never show up here, whatever `status` says
    conds = [Listing.status == status, Listing.status != "draft"]
    if q:
        pat = _like(q)
        conds.append(or_(Listing.title.ilike(pat, escape="\\"), Listing.description.ilike(pat, escape="\\")))
    if category:
        conds.append(Listing.category == category)
    if subcategory:
        conds.append(Listing.subcategory == subcategory)
    if condition:
        conds.append(Listing.condition == condition)
    if province:
        conds.append(Listing.province == province)
    if city:
        conds.append(Listing.city == city)
    if min_price is not None:
        conds.append(Listing.current_bid >= min_price)
    if max_price is not None:
        conds.append(Listing.current_bid <= max_price)
    if listing_type:
        conds.append(Listing.listing_type == listing_type)
    if seller_rating:
        conds.append(Listing.seller_rating >= seller_rating)
    if seller_id:
        conds.append(Listing.seller_id == seller_id)

    sort_options = {
        "ending_soonest": [Listing.end_time.asc()],
        "newly_listed": [Listing.created_at.desc()],
        "lowest_price": [Listing.current_bid.asc()],
        "highest_price": [Listing.current_bid.desc()],
        "most_bids": [Listing.bid_count.desc()],
    }
    order = sort_options.get(sort, sort_options["ending_soonest"]) + [Listing.id.asc()]

    rows = (await session.execute(
        select(Listing).where(*conds).order_by(*order).offset((page - 1) * limit).limit(limit)
    )).scalars().all()
    total = (await session.execute(select(func.count()).select_from(Listing).where(*conds))).scalar_one()

    return {
        "listings": [_public(d) for d in to_dicts(rows)],
        "total": total,
        "page": page,
        "pages": math.ceil(total / limit) if total > 0 else 1
    }


@router.get("/listings/featured")
async def get_featured_listings(session: AsyncSession = Depends(get_session)):
    # Get popular auctions (most bids, ending soon)
    rows = (await session.execute(
        select(Listing)
        .where(Listing.status == "active", Listing.listing_type.in_(["auction", "auction_bin"]))
        .order_by(Listing.bid_count.desc(), Listing.end_time.asc())
        .limit(8)
    )).scalars().all()
    return {"listings": [_public(d) for d in to_dicts(rows)]}


@router.get("/listings/ending-soon")
async def get_ending_soon(session: AsyncSession = Depends(get_session)):
    # Auctions ending in next 6 hours
    cutoff = datetime.now(timezone.utc) + timedelta(hours=6)
    rows = (await session.execute(
        select(Listing)
        .where(Listing.status == "active", Listing.listing_type.in_(["auction", "auction_bin"]),
               Listing.end_time <= cutoff)
        .order_by(Listing.end_time.asc())
        .limit(12)
    )).scalars().all()
    return {"listings": [_public(d) for d in to_dicts(rows)]}


@router.get("/listings/recent-bids")
async def get_recent_bids(limit: int = 10, session: AsyncSession = Depends(get_session)):
    """The latest bid on each of the most recently bid-on live auctions, for the home page feed.
    One row per lot, so the feed moves across items. Amount, lot and time only:
    who bid is never shown (bid history stays private)."""
    limit = max(1, min(limit, 20))
    rows = (await session.execute(
        select(Bid.id, Bid.amount, Bid.created_at, Listing.id, Listing.title, Listing.city, Listing.images)
        .join(Listing, Listing.id == Bid.listing_id)
        .where(Listing.status == "active", Listing.listing_type.in_(["auction", "auction_bin"]))
        .order_by(Bid.created_at.desc())
        .limit(limit * 8)
    )).all()
    seen, bids = set(), []
    for bid_id, amount, created_at, listing_id, title, city, images in rows:
        if listing_id in seen:
            continue
        seen.add(listing_id)
        bids.append({"id": bid_id, "amount": float(amount), "created_at": created_at.isoformat(),
                     "listing_id": listing_id, "title": title, "city": city, "image": (images or [None])[0]})
        if len(bids) == limit:
            break
    return {"bids": bids}


@router.get("/listings/{listing_id}/bids")
async def get_listing_bids(listing_id: str, limit: int = 3, session: AsyncSession = Depends(get_session)):
    """Latest bids on one live lot, names masked, for the home page. Unlike GET /listings/{id} it does not count a view."""
    rows = (await session.execute(
        select(Bid).join(Listing, Listing.id == Bid.listing_id)
        .where(Bid.listing_id == listing_id, Listing.status == "active")
        .order_by(Bid.created_at.desc()).limit(max(1, min(limit, 10)))
    )).scalars().all()
    return {"bids": [{"amount": float(b.amount), "bidder_name": mask_name(b.bidder_name or ""),
                      "created_at": b.created_at.isoformat()} for b in rows]}


@router.get("/listings/{listing_id}")
async def get_listing(listing_id: str, request: Request, session: AsyncSession = Depends(get_session)):
    user = await get_optional_user(request)

    obj = await session.get(Listing, listing_id)
    if not obj:
        raise HTTPException(status_code=404, detail="Listing not found")
    is_owner = bool(user) and (user["_id"] == obj.seller_id or user.get("role") == "admin")
    if obj.status == "draft" and not is_owner:
        raise HTTPException(status_code=404, detail="Listing not found")

    # Response carries the pre-increment document (as before)
    listing = listing_dict(obj, user if user else None)
    if not is_owner:
        _public(listing)

    # Increment view count atomically
    await session.execute(update(Listing).where(Listing.id == listing_id).values(views_count=Listing.views_count + 1))
    await session.commit()

    # Get bid history (masked usernames for non-sellers)
    bid_rows = (await session.execute(
        select(Bid).where(Bid.listing_id == listing_id).order_by(Bid.created_at.desc()).limit(50)
    )).scalars().all()
    bids = []
    for bid in bid_rows:
        bidder_name = bid.bidder_name or ""
        if user and (listing["seller_id"] == user["_id"] or bid.bidder_id == user["_id"]):
            masked_name = bidder_name
        else:
            masked_name = mask_name(bidder_name)
        bids.append({
            "amount": float(bid.amount),
            "bidder_name": masked_name,
            "created_at": bid.created_at.isoformat(),
            "is_auto_bid": bool(bid.is_auto_bid)
        })
    listing["bid_history"] = bids

    # Check if user is watching
    if user:
        watching = (await session.execute(
            select(Watchlist.id).where(Watchlist.user_id == user["_id"], Watchlist.listing_id == listing_id)
        )).first()
        listing["is_watching"] = watching is not None
        listing["is_seller"] = listing["seller_id"] == user["_id"]
    else:
        listing["is_watching"] = False
        listing["is_seller"] = False

    # Get related items
    related = (await session.execute(
        select(Listing).where(Listing.category == obj.category, Listing.status == "active", Listing.id != listing_id)
        .limit(6)
    )).scalars().all()
    listing["related_items"] = [_public(d) for d in to_dicts(related)]

    # Get seller info
    seller = await session.get(User, obj.seller_id)
    if seller:
        rep = await reputation(session, seller.id)
        listing["seller_verified"] = rep["verified"]
        listing["seller_info"] = {
            "full_name": public_name(seller),
            "city": seller.city,
            "seller_rating": seller.seller_rating or 0,
            "total_ratings": seller.total_ratings or 0,
            "positive_percentage": calculate_positive_percentage(
                {"total_ratings": seller.total_ratings or 0, "positive_ratings": seller.positive_ratings or 0}),
            "verification_badge": seller.verification_badge,
            "id_checked": rep["id_checked"],
            "verified": rep["verified"],
            "tiers": rep["tiers"],
            "total_sales": seller.total_sales or 0,
            "member_since": seller.created_at.isoformat() if seller.created_at else None
        }

    return listing


# Relist Item
@router.post("/listings/{listing_id}/relist")
async def relist_item(listing_id: str, duration_days: int = 7, user: dict = Depends(get_verified_user),
                      session: AsyncSession = Depends(get_session)):
    listing = await session.get(Listing, listing_id)
    if not listing:
        raise HTTPException(status_code=404, detail="Listing not found")

    if listing.seller_id != user["_id"]:
        raise HTTPException(status_code=403, detail="Not authorized")

    if listing.status not in ["ended", "unsold"]:
        raise HTTPException(status_code=400, detail="Can only relist ended or unsold items")

    await _check_quota(session, user)  # a relist counts toward the monthly limit

    now = datetime.now(timezone.utc)
    listing.submitted_at = now
    listing.status = "pending"
    listing.start_time = now
    listing.end_time = now + timedelta(days=duration_days)
    listing.current_bid = listing.starting_bid
    listing.bid_count = 0
    listing.highest_bidder_id = None
    listing.highest_bidder_name = None
    listing.highest_bidder_max_bid = None
    listing.reserve_met = False if listing.reserve_price else True
    listing.winner_id = None
    listing.sold_price = None
    await session.commit()

    return {"message": "Item relisted for approval"}


# Reporting
@router.post("/listings/{listing_id}/report")
async def report_listing(listing_id: str, report: ReportCreate, user: dict = Depends(get_verified_user),
                         session: AsyncSession = Depends(get_session)):
    listing = await session.get(Listing, listing_id)
    if not listing:
        raise HTTPException(status_code=404, detail="Listing not found")

    session.add(Report(
        listing_id=listing_id,
        listing_title=listing.title,
        reporter_id=user["_id"],
        reporter_email=user["email"],
        reason=report.reason,
        description=report.description,
        status="pending",
    ))
    await session.commit()

    return {"message": "Report submitted"}
