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
from app.security import hash_password, verify_password, create_access_token, create_refresh_token
from app.deps import get_current_user, get_optional_user, require_admin
from app.constants import *
from app.schemas import *
from app.realtime import sio, broadcast_bid_update, broadcast_auction_end, send_user_notification, create_notification

router = APIRouter()

# Listings/Auctions
@router.post("/listings", status_code=201)
async def create_listing(listing: AuctionCreate, user: dict = Depends(get_current_user)):
    # Validate reserve price
    if listing.reserve_price and listing.reserve_price < listing.starting_bid:
        raise HTTPException(status_code=400, detail="Reserve price must be higher than starting bid")
    
    # Validate BIN price
    if listing.buy_it_now_price and listing.buy_it_now_price <= listing.starting_bid:
        raise HTTPException(status_code=400, detail="Buy It Now price must be higher than starting bid")
    
    end_time = datetime.now(timezone.utc) + timedelta(days=listing.duration_days)
    
    listing_doc = {
        "title": listing.title,
        "category": listing.category,
        "subcategory": listing.subcategory,
        "description": listing.description,
        "city": listing.city,
        "province": listing.province,
        "images": listing.images,
        "condition": listing.condition,
        "listing_type": listing.listing_type,
        # Pricing
        "starting_bid": listing.starting_bid,
        "current_bid": listing.starting_bid,
        "reserve_price": listing.reserve_price,
        "reserve_met": False if listing.reserve_price else True,
        "buy_it_now_price": listing.buy_it_now_price,
        "accepts_best_offer": listing.accepts_best_offer,
        # Shipping
        "shipping_cost": listing.shipping_cost,
        "shipping_from": listing.shipping_from,
        # Timing
        "duration_days": listing.duration_days,
        "start_time": datetime.now(timezone.utc).isoformat(),
        "end_time": end_time.isoformat(),
        # Seller info
        "seller_id": user["_id"],
        "seller_name": user["full_name"],
        "seller_city": user["city"],
        "seller_verified": user.get("verification_badge", False),
        "seller_rating": user.get("seller_rating", 0),
        "seller_total_ratings": user.get("total_ratings", 0),
        "seller_positive_pct": calculate_positive_percentage(user),
        # Bidding
        "bid_count": 0,
        "bid_increment": get_bid_increment(listing.starting_bid),
        "highest_bidder_id": None,
        "highest_bidder_name": None,
        "highest_bidder_max_bid": None,  # For proxy bidding
        # Status
        "status": "pending",
        "winner_id": None,
        "sold_price": None,
        "watchers_count": 0,
        "views_count": 0,
        "created_at": datetime.now(timezone.utc).isoformat()
    }
    
    result = await db.listings.insert_one(listing_doc)
    listing_doc["_id"] = str(result.inserted_id)
    listing_doc["seller_id"] = str(listing_doc["seller_id"])
    
    return listing_doc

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
    free_shipping: Optional[bool] = None,
    status: str = "active",
    sort: str = "ending_soonest",
    page: int = 1,
    limit: int = 24
):
    query = {"status": status}
    
    if q:
        query["$or"] = [
            {"title": {"$regex": q, "$options": "i"}},
            {"description": {"$regex": q, "$options": "i"}}
        ]
    if category:
        query["category"] = category
    if subcategory:
        query["subcategory"] = subcategory
    if condition:
        query["condition"] = condition
    if province:
        query["province"] = province
    if city:
        query["city"] = city
    if min_price is not None:
        query["current_bid"] = {"$gte": min_price}
    if max_price is not None:
        query["current_bid"] = {**query.get("current_bid", {}), "$lte": max_price}
    if listing_type:
        query["listing_type"] = listing_type
    if seller_rating:
        query["seller_rating"] = {"$gte": seller_rating}
    if free_shipping:
        query["shipping_cost"] = 0
    
    # Sorting
    sort_options = {
        "ending_soonest": [("end_time", 1)],
        "newly_listed": [("created_at", -1)],
        "lowest_price": [("current_bid", 1)],
        "highest_price": [("current_bid", -1)],
        "most_bids": [("bid_count", -1)]
    }
    sort_order = sort_options.get(sort, [("end_time", 1)])
    
    skip = (page - 1) * limit
    cursor = db.listings.find(query).sort(sort_order).skip(skip).limit(limit)
    
    listings = []
    async for doc in cursor:
        doc["_id"] = str(doc["_id"])
        doc["seller_id"] = str(doc["seller_id"])
        listings.append(doc)
    
    total = await db.listings.count_documents(query)
    
    return {
        "listings": listings,
        "total": total,
        "page": page,
        "pages": math.ceil(total / limit) if total > 0 else 1
    }

@router.get("/listings/featured")
async def get_featured_listings():
    # Get popular auctions (most bids, ending soon)
    cursor = db.listings.find(
        {"status": "active", "listing_type": {"$in": ["auction", "auction_bin"]}}
    ).sort([("bid_count", -1), ("end_time", 1)]).limit(8)
    
    listings = []
    async for doc in cursor:
        doc["_id"] = str(doc["_id"])
        doc["seller_id"] = str(doc["seller_id"])
        listings.append(doc)
    
    return {"listings": listings}

@router.get("/listings/ending-soon")
async def get_ending_soon():
    # Auctions ending in next 6 hours
    cutoff = datetime.now(timezone.utc) + timedelta(hours=6)
    cursor = db.listings.find(
        {
            "status": "active",
            "listing_type": {"$in": ["auction", "auction_bin"]},
            "end_time": {"$lte": cutoff.isoformat()}
        }
    ).sort("end_time", 1).limit(12)
    
    listings = []
    async for doc in cursor:
        doc["_id"] = str(doc["_id"])
        doc["seller_id"] = str(doc["seller_id"])
        listings.append(doc)
    
    return {"listings": listings}

@router.get("/listings/{listing_id}")
async def get_listing(listing_id: str, request: Request):
    user = await get_optional_user(request)
    
    try:
        listing = await db.listings.find_one({"_id": ObjectId(listing_id)})
    except:
        raise HTTPException(status_code=404, detail="Listing not found")
    
    if not listing:
        raise HTTPException(status_code=404, detail="Listing not found")
    
    # Increment view count
    await db.listings.update_one({"_id": ObjectId(listing_id)}, {"$inc": {"views_count": 1}})
    
    listing["_id"] = str(listing["_id"])
    listing["seller_id"] = str(listing["seller_id"])
    
    # Get bid history (masked usernames for non-sellers)
    bids_cursor = db.bids.find({"listing_id": listing_id}).sort("created_at", -1).limit(50)
    bids = []
    async for bid in bids_cursor:
        bidder_name = bid["bidder_name"]
        # Mask username unless user is the seller or the bidder
        if user and (listing["seller_id"] == user["_id"] or bid["bidder_id"] == user["_id"]):
            masked_name = bidder_name
        else:
            masked_name = bidder_name[:1] + "***" + bidder_name[-1:] if len(bidder_name) > 2 else "***"
        bids.append({
            "amount": bid["amount"],
            "bidder_name": masked_name,
            "created_at": bid["created_at"],
            "is_auto_bid": bid.get("is_auto_bid", False)
        })
    
    listing["bid_history"] = bids
    
    # Check if user is watching
    if user:
        watching = await db.watchlist.find_one({"user_id": user["_id"], "listing_id": listing_id})
        listing["is_watching"] = watching is not None
        listing["is_seller"] = listing["seller_id"] == user["_id"]
    else:
        listing["is_watching"] = False
        listing["is_seller"] = False
    
    # Get related items
    related_cursor = db.listings.find(
        {"category": listing["category"], "status": "active", "_id": {"$ne": ObjectId(listing_id)}}
    ).limit(6)
    related = []
    async for doc in related_cursor:
        doc["_id"] = str(doc["_id"])
        doc["seller_id"] = str(doc["seller_id"])
        related.append(doc)
    listing["related_items"] = related
    
    # Get seller info
    seller = await db.users.find_one({"_id": ObjectId(listing["seller_id"])})
    if seller:
        listing["seller_info"] = {
            "full_name": seller["full_name"],
            "city": seller["city"],
            "seller_rating": seller.get("seller_rating", 0),
            "total_ratings": seller.get("total_ratings", 0),
            "positive_percentage": calculate_positive_percentage(seller),
            "verification_badge": seller.get("verification_badge", False),
            "total_sales": seller.get("total_sales", 0),
            "member_since": seller.get("created_at")
        }
    
    return listing

# Relist Item
@router.post("/listings/{listing_id}/relist")
async def relist_item(listing_id: str, duration_days: int = 7, user: dict = Depends(get_current_user)):
    try:
        listing = await db.listings.find_one({"_id": ObjectId(listing_id)})
    except:
        raise HTTPException(status_code=404, detail="Listing not found")
    
    if not listing:
        raise HTTPException(status_code=404, detail="Listing not found")
    
    if str(listing["seller_id"]) != user["_id"]:
        raise HTTPException(status_code=403, detail="Not authorized")
    
    if listing["status"] not in ["ended", "unsold"]:
        raise HTTPException(status_code=400, detail="Can only relist ended or unsold items")
    
    end_time = datetime.now(timezone.utc) + timedelta(days=duration_days)
    
    await db.listings.update_one(
        {"_id": ObjectId(listing_id)},
        {
            "$set": {
                "status": "pending",
                "start_time": datetime.now(timezone.utc).isoformat(),
                "end_time": end_time.isoformat(),
                "current_bid": listing["starting_bid"],
                "bid_count": 0,
                "highest_bidder_id": None,
                "highest_bidder_name": None,
                "highest_bidder_max_bid": None,
                "reserve_met": False if listing.get("reserve_price") else True,
                "winner_id": None,
                "sold_price": None
            }
        }
    )
    
    return {"message": "Item relisted for approval"}

# Reporting
@router.post("/listings/{listing_id}/report")
async def report_listing(listing_id: str, report: ReportCreate, user: dict = Depends(get_current_user)):
    listing = await db.listings.find_one({"_id": ObjectId(listing_id)})
    if not listing:
        raise HTTPException(status_code=404, detail="Listing not found")
    
    report_doc = {
        "listing_id": listing_id,
        "listing_title": listing["title"],
        "reporter_id": user["_id"],
        "reporter_email": user["email"],
        "reason": report.reason,
        "description": report.description,
        "status": "pending",
        "created_at": datetime.now(timezone.utc).isoformat()
    }
    await db.reports.insert_one(report_doc)
    
    return {"message": "Report submitted"}
