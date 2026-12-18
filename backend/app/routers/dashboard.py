from typing import Optional

from fastapi import APIRouter, Depends
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.pg import get_session
from app.models import Listing, Bid, Offer, Transaction, User
from app.serialize import to_dict, to_dicts
from app.deps import get_current_user
from app.constants import calculate_positive_percentage

router = APIRouter()


# User Dashboard
@router.get("/users/me/bids")
async def get_my_bids(user: dict = Depends(get_current_user), session: AsyncSession = Depends(get_session)):
    bids = (await session.execute(
        select(Bid).where(Bid.bidder_id == user["_id"]).order_by(Bid.created_at.desc())
    )).scalars().all()

    latest = {}  # newest bid per listing, in newest-first order
    for bid in bids:
        latest.setdefault(bid.listing_id, bid)

    listings = {}
    if latest:
        rows = (await session.execute(select(Listing).where(Listing.id.in_(list(latest))))).scalars().all()
        listings = {l.id: l for l in rows}

    out = []
    for lid, bid in latest.items():
        listing = listings.get(lid)
        if not listing:
            continue
        d = to_dict(listing)
        mine = bid.max_bid if bid.max_bid is not None else bid.amount
        d["my_max_bid"] = float(mine) if mine is not None else 0
        d["is_winning"] = listing.highest_bidder_id == user["_id"]
        out.append(d)
    return {"bids": out}


@router.get("/users/me/listings")
async def get_my_listings(user: dict = Depends(get_current_user), status: Optional[str] = None,
                          session: AsyncSession = Depends(get_session)):
    stmt = select(Listing).where(Listing.seller_id == user["_id"])
    if status:
        stmt = stmt.where(Listing.status == status)
    rows = (await session.execute(stmt.order_by(Listing.created_at.desc()))).scalars().all()
    return {"listings": to_dicts(rows)}


@router.get("/users/me/purchases")
async def get_my_purchases(user: dict = Depends(get_current_user), session: AsyncSession = Depends(get_session)):
    rows = (await session.execute(
        select(Transaction, Listing).join(Listing, Listing.id == Transaction.listing_id)
        .where(Transaction.buyer_id == user["_id"]).order_by(Transaction.created_at.desc())
    )).all()
    purchases = []
    for t, listing in rows:
        d = to_dict(t)
        d["listing"] = to_dict(listing)
        purchases.append(d)
    return {"purchases": purchases}


@router.get("/users/me/sales")
async def get_my_sales(user: dict = Depends(get_current_user), session: AsyncSession = Depends(get_session)):
    rows = (await session.execute(
        select(Transaction, Listing, User.full_name)
        .join(Listing, Listing.id == Transaction.listing_id)
        .outerjoin(User, User.id == Transaction.buyer_id)
        .where(Transaction.seller_id == user["_id"]).order_by(Transaction.created_at.desc())
    )).all()
    sales = []
    for t, listing, buyer_name in rows:
        d = to_dict(t)
        d["listing"] = to_dict(listing)
        if buyer_name is not None:
            d["buyer_name"] = buyer_name
        sales.append(d)
    return {"sales": sales}


# Seller Dashboard Stats
@router.get("/users/me/seller-stats")
async def get_seller_stats(user: dict = Depends(get_current_user), session: AsyncSession = Depends(get_session)):
    counts = dict((await session.execute(
        select(Listing.status, func.count()).where(Listing.seller_id == user["_id"]).group_by(Listing.status)
    )).all())

    # Totals on active listings
    watchers, views = (await session.execute(
        select(func.coalesce(func.sum(Listing.watchers_count), 0), func.coalesce(func.sum(Listing.views_count), 0))
        .where(Listing.seller_id == user["_id"], Listing.status == "active")
    )).one()

    return {
        "active_listings": counts.get("active", 0),
        "pending_listings": counts.get("pending", 0),
        "sold_listings": counts.get("sold", 0),
        "unsold_listings": counts.get("unsold", 0),
        "total_watchers": int(watchers),
        "total_views": int(views),
        "total_sales": user.get("total_sales", 0),
        "total_revenue": user.get("total_sales_amount", 0),
        "seller_rating": user.get("seller_rating", 0),
        "total_ratings": user.get("total_ratings", 0),
        "positive_percentage": calculate_positive_percentage(user),
    }


# Offers
def _offers_with_listing(rows):
    out = []
    for offer, listing in rows:
        d = to_dict(offer)
        d["listing"] = to_dict(listing)
        out.append(d)
    return out


@router.get("/users/me/offers")
async def get_my_offers(user: dict = Depends(get_current_user), session: AsyncSession = Depends(get_session)):
    rows = (await session.execute(
        select(Offer, Listing).join(Listing, Listing.id == Offer.listing_id)
        .where(Offer.buyer_id == user["_id"]).order_by(Offer.created_at.desc())
    )).all()
    return {"offers": _offers_with_listing(rows)}


@router.get("/users/me/offers/incoming")
async def get_incoming_offers(user: dict = Depends(get_current_user), session: AsyncSession = Depends(get_session)):
    rows = (await session.execute(
        select(Offer, Listing).join(Listing, Listing.id == Offer.listing_id)
        .where(Listing.seller_id == user["_id"], Offer.status.in_(("pending", "countered")))
        .order_by(Offer.created_at.desc())
    )).all()
    return {"offers": _offers_with_listing(rows)}
