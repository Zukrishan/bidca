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

# User Dashboard
@router.get("/users/me/bids")
async def get_my_bids(user: dict = Depends(get_current_user)):
    cursor = db.bids.find({"bidder_id": user["_id"]}).sort("created_at", -1)
    
    bids_by_listing = {}
    async for bid in cursor:
        if bid["listing_id"] not in bids_by_listing:
            listing = await db.listings.find_one({"_id": ObjectId(bid["listing_id"])})
            if listing:
                listing["_id"] = str(listing["_id"])
                listing["seller_id"] = str(listing["seller_id"])
                listing["my_max_bid"] = bid.get("max_bid", bid.get("amount", 0))
                listing["is_winning"] = str(listing.get("highest_bidder_id")) == user["_id"]
                bids_by_listing[bid["listing_id"]] = listing
    
    return {"bids": list(bids_by_listing.values())}

@router.get("/users/me/listings")
async def get_my_listings(user: dict = Depends(get_current_user), status: Optional[str] = None):
    query = {"seller_id": user["_id"]}
    if status:
        query["status"] = status
    
    cursor = db.listings.find(query).sort("created_at", -1)
    listings = []
    async for doc in cursor:
        doc["_id"] = str(doc["_id"])
        doc["seller_id"] = str(doc["seller_id"])
        listings.append(doc)
    
    return {"listings": listings}

@router.get("/users/me/purchases")
async def get_my_purchases(user: dict = Depends(get_current_user)):
    cursor = db.transactions.find({"buyer_id": user["_id"]}).sort("created_at", -1)
    
    purchases = []
    async for t in cursor:
        listing = await db.listings.find_one({"_id": ObjectId(t["listing_id"])})
        if listing:
            listing["_id"] = str(listing["_id"])
            listing["seller_id"] = str(listing["seller_id"])
            t["listing"] = listing
            t["_id"] = str(t["_id"])
            purchases.append(t)
    
    return {"purchases": purchases}

@router.get("/users/me/sales")
async def get_my_sales(user: dict = Depends(get_current_user)):
    cursor = db.transactions.find({"seller_id": user["_id"]}).sort("created_at", -1)
    
    sales = []
    async for t in cursor:
        listing = await db.listings.find_one({"_id": ObjectId(t["listing_id"])})
        if listing:
            listing["_id"] = str(listing["_id"])
            listing["seller_id"] = str(listing["seller_id"])
            t["listing"] = listing
            t["_id"] = str(t["_id"])
            
            # Get buyer info
            buyer = await db.users.find_one({"_id": ObjectId(t["buyer_id"])})
            if buyer:
                t["buyer_name"] = buyer["full_name"]
            sales.append(t)
    
    return {"sales": sales}

# Seller Dashboard Stats
@router.get("/users/me/seller-stats")
async def get_seller_stats(user: dict = Depends(get_current_user)):
    active_listings = await db.listings.count_documents({"seller_id": user["_id"], "status": "active"})
    pending_listings = await db.listings.count_documents({"seller_id": user["_id"], "status": "pending"})
    sold_listings = await db.listings.count_documents({"seller_id": user["_id"], "status": "sold"})
    unsold_listings = await db.listings.count_documents({"seller_id": user["_id"], "status": "unsold"})
    
    # Total watchers on active listings
    pipeline = [
        {"$match": {"seller_id": user["_id"], "status": "active"}},
        {"$group": {"_id": None, "total_watchers": {"$sum": "$watchers_count"}, "total_views": {"$sum": "$views_count"}}}
    ]
    result = await db.listings.aggregate(pipeline).to_list(1)
    watchers = result[0]["total_watchers"] if result else 0
    views = result[0]["total_views"] if result else 0
    
    # Active bids
    active_bids = await db.bids.count_documents({
        "listing_id": {"$in": [str(l["_id"]) async for l in db.listings.find({"seller_id": user["_id"], "status": "active"})]}
    })
    
    return {
        "active_listings": active_listings,
        "pending_listings": pending_listings,
        "sold_listings": sold_listings,
        "unsold_listings": unsold_listings,
        "total_watchers": watchers,
        "total_views": views,
        "total_sales": user.get("total_sales", 0),
        "total_revenue": user.get("total_sales_amount", 0),
        "seller_rating": user.get("seller_rating", 0),
        "total_ratings": user.get("total_ratings", 0),
        "positive_percentage": calculate_positive_percentage(user)
    }
