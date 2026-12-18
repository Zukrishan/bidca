from fastapi import APIRouter, HTTPException, Request, Depends
from typing import Optional
from datetime import datetime, timezone, timedelta
import math

from sqlalchemy import select, update, func, or_
from sqlalchemy.ext.asyncio import AsyncSession

from app.pg import get_session
from app.models import Listing, Bid, Watchlist, User, Report
from app.serialize import to_dict, to_dicts, listing_dict, mask_name
from app.deps import get_current_user, get_optional_user
from app.constants import calculate_positive_percentage, get_bid_increment, CATEGORIES
from app.reputation import reputation
from app.schemas import AuctionCreate, ReportCreate, ListingEdit

router = APIRouter()


def _like(q: str) -> str:
    esc = q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{esc}%"


# Listings/Auctions
@router.post("/listings", status_code=201)
async def create_listing(listing: AuctionCreate, user: dict = Depends(get_current_user),
                         session: AsyncSession = Depends(get_session)):
    # Fixed price: the price is buy_it_now_price; starting_bid mirrors it and there is no reserve
    if listing.listing_type == "fixed_price":
        price = listing.buy_it_now_price or listing.starting_bid
        if not price or price <= 0:
            raise HTTPException(status_code=400, detail="Fixed-price listings need a price")
        listing.starting_bid = listing.buy_it_now_price = price
        listing.reserve_price = None

    # Validate reserve price
    if listing.reserve_price and listing.reserve_price < listing.starting_bid:
        raise HTTPException(status_code=400, detail="Reserve price must be higher than starting bid")

    # Validate BIN price
    if (listing.listing_type != "fixed_price" and listing.buy_it_now_price
            and listing.buy_it_now_price <= listing.starting_bid):
        raise HTTPException(status_code=400, detail="Buy It Now price must be higher than starting bid")

    now = datetime.now(timezone.utc)
    obj = Listing(
        title=listing.title,
        category=listing.category,
        subcategory=listing.subcategory,
        description=listing.description,
        city=listing.city,
        province=listing.province,
        images=listing.images,
        condition=listing.condition,
        listing_type=listing.listing_type,
        starting_bid=listing.starting_bid,
        current_bid=listing.starting_bid,
        reserve_price=listing.reserve_price,
        reserve_met=False if listing.reserve_price else True,
        buy_it_now_price=listing.buy_it_now_price,
        accepts_best_offer=listing.accepts_best_offer,
        shipping_cost=listing.shipping_cost,
        shipping_from=listing.shipping_from,
        duration_days=listing.duration_days,
        start_time=now,
        end_time=now + timedelta(days=listing.duration_days),
        seller_id=user["_id"],
        seller_name=user["full_name"],
        seller_city=user["city"],
        seller_verified=(await reputation(session, user["_id"]))["verified"],  # computed: 2+ completed transactions
        seller_rating=user.get("seller_rating", 0),
        seller_total_ratings=user.get("total_ratings", 0),
        seller_positive_pct=calculate_positive_percentage(user),
        bid_count=0,
        bid_increment=get_bid_increment(listing.starting_bid),
        status="pending",
        watchers_count=0,
        views_count=0,
        created_at=now,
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

    if obj.status not in ("pending", "active", "rejected"):
        await fail(400, "This listing can no longer be edited")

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
    category = data.get("category", obj.category)
    if "category" in data and category not in CATEGORIES:
        await fail(400, "Invalid category")
    if data.get("subcategory") is not None and data["subcategory"] not in CATEGORIES.get(category, []):
        await fail(400, "Invalid subcategory")
    if "category" in data and "subcategory" not in data and obj.subcategory not in CATEGORIES.get(category, []):
        data["subcategory"] = None
    for k in ("title", "description", "category", "city", "shipping_from", "condition",
              "starting_bid", "listing_type", "duration_days", "images", "shipping_cost", "accepts_best_offer"):
        if k in data and data[k] is None:
            await fail(400, f"{k} cannot be null")

    # Same price validations as create
    starting = data.get("starting_bid", float(obj.starting_bid))
    reserve = data["reserve_price"] if "reserve_price" in data else (
        float(obj.reserve_price) if obj.reserve_price is not None else None)
    bin_price = data["buy_it_now_price"] if "buy_it_now_price" in data else (
        float(obj.buy_it_now_price) if obj.buy_it_now_price is not None else None)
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
        if "duration_days" in data:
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
    free_shipping: Optional[bool] = None,
    status: str = "active",
    sort: str = "ending_soonest",
    page: int = 1,
    limit: int = 24,
    session: AsyncSession = Depends(get_session),
):
    # limit/page < 1 used to crash (ZeroDivisionError / negative skip): now a 400
    if limit < 1 or page < 1:
        raise HTTPException(status_code=400, detail="page and limit must be at least 1")

    conds = [Listing.status == status]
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
    if free_shipping:
        conds.append(Listing.shipping_cost == 0)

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
        "listings": to_dicts(rows),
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
    return {"listings": to_dicts(rows)}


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
    return {"listings": to_dicts(rows)}


@router.get("/listings/{listing_id}")
async def get_listing(listing_id: str, request: Request, session: AsyncSession = Depends(get_session)):
    user = await get_optional_user(request)

    obj = await session.get(Listing, listing_id)
    if not obj:
        raise HTTPException(status_code=404, detail="Listing not found")

    # Response carries the pre-increment document (as before)
    listing = listing_dict(obj, user if user else None)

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
    listing["related_items"] = to_dicts(related)

    # Get seller info
    seller = await session.get(User, obj.seller_id)
    if seller:
        rep = await reputation(session, seller.id)
        listing["seller_verified"] = rep["verified"]
        listing["seller_info"] = {
            "full_name": seller.full_name,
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
async def relist_item(listing_id: str, duration_days: int = 7, user: dict = Depends(get_current_user),
                      session: AsyncSession = Depends(get_session)):
    listing = await session.get(Listing, listing_id)
    if not listing:
        raise HTTPException(status_code=404, detail="Listing not found")

    if listing.seller_id != user["_id"]:
        raise HTTPException(status_code=403, detail="Not authorized")

    if listing.status not in ["ended", "unsold"]:
        raise HTTPException(status_code=400, detail="Can only relist ended or unsold items")

    now = datetime.now(timezone.utc)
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
async def report_listing(listing_id: str, report: ReportCreate, user: dict = Depends(get_current_user),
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
