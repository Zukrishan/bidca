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

# Watchlist
@router.post("/listings/{listing_id}/watch")
async def watch_listing(listing_id: str, user: dict = Depends(get_current_user)):
    existing = await db.watchlist.find_one({"user_id": user["_id"], "listing_id": listing_id})
    
    if existing:
        # Remove from watchlist
        await db.watchlist.delete_one({"_id": existing["_id"]})
        await db.listings.update_one({"_id": ObjectId(listing_id)}, {"$inc": {"watchers_count": -1}})
        return {"watching": False, "message": "Removed from watchlist"}
    else:
        # Add to watchlist
        await db.watchlist.insert_one({
            "user_id": user["_id"],
            "listing_id": listing_id,
            "created_at": datetime.now(timezone.utc).isoformat()
        })
        await db.listings.update_one({"_id": ObjectId(listing_id)}, {"$inc": {"watchers_count": 1}})
        return {"watching": True, "message": "Added to watchlist"}

@router.get("/users/me/watchlist")
async def get_watchlist(user: dict = Depends(get_current_user)):
    cursor = db.watchlist.find({"user_id": user["_id"]}).sort("created_at", -1)
    
    items = []
    async for watch in cursor:
        listing = await db.listings.find_one({"_id": ObjectId(watch["listing_id"])})
        if listing:
            listing["_id"] = str(listing["_id"])
            listing["seller_id"] = str(listing["seller_id"])
            items.append(listing)
    
    return {"watchlist": items}

# Saved Searches
@router.post("/saved-searches")
async def create_saved_search(search: SavedSearchCreate, user: dict = Depends(get_current_user)):
    search_doc = {
        "user_id": user["_id"],
        "name": search.name,
        "query": search.query,
        "category": search.category,
        "min_price": search.min_price,
        "max_price": search.max_price,
        "notify": True,
        "created_at": datetime.now(timezone.utc).isoformat()
    }
    
    result = await db.saved_searches.insert_one(search_doc)
    return {"message": "Search saved", "id": str(result.inserted_id)}

@router.get("/saved-searches")
async def get_saved_searches(user: dict = Depends(get_current_user)):
    cursor = db.saved_searches.find({"user_id": user["_id"]})
    searches = []
    async for s in cursor:
        s["_id"] = str(s["_id"])
        searches.append(s)
    return {"saved_searches": searches}

@router.delete("/saved-searches/{search_id}")
async def delete_saved_search(search_id: str, user: dict = Depends(get_current_user)):
    await db.saved_searches.delete_one({"_id": ObjectId(search_id), "user_id": user["_id"]})
    return {"message": "Search deleted"}

# Feedback System
@router.post("/transactions/{transaction_id}/feedback")
async def leave_feedback(transaction_id: str, feedback: FeedbackCreate, user: dict = Depends(get_current_user)):
    try:
        transaction = await db.transactions.find_one({"_id": ObjectId(transaction_id)})
    except:
        raise HTTPException(status_code=404, detail="Transaction not found")
    
    if not transaction:
        raise HTTPException(status_code=404, detail="Transaction not found")
    
    # Determine who is leaving feedback
    if transaction["buyer_id"] == user["_id"]:
        target_id = transaction["seller_id"]
        feedback_type = "buyer_to_seller"
    elif transaction["seller_id"] == user["_id"]:
        target_id = transaction["buyer_id"]
        feedback_type = "seller_to_buyer"
    else:
        raise HTTPException(status_code=403, detail="Not authorized")
    
    # Check if already left feedback
    existing = await db.feedback.find_one({
        "transaction_id": transaction_id,
        "from_user_id": user["_id"]
    })
    if existing:
        raise HTTPException(status_code=400, detail="You have already left feedback for this transaction")
    
    feedback_doc = {
        "transaction_id": transaction_id,
        "listing_id": transaction["listing_id"],
        "from_user_id": user["_id"],
        "from_user_name": user["full_name"],
        "to_user_id": target_id,
        "rating": feedback.rating,
        "comment": feedback.comment,
        "feedback_type": feedback_type,
        "created_at": datetime.now(timezone.utc).isoformat()
    }
    
    await db.feedback.insert_one(feedback_doc)
    
    # Update target user's rating stats
    rating_field = f"{feedback.rating}_ratings"
    await db.users.update_one(
        {"_id": ObjectId(target_id)},
        {"$inc": {"total_ratings": 1, rating_field: 1}}
    )
    
    # Recalculate seller rating
    target_user = await db.users.find_one({"_id": ObjectId(target_id)})
    if target_user:
        total = target_user.get("total_ratings", 0)
        positive = target_user.get("positive_ratings", 0)
        neutral = target_user.get("neutral_ratings", 0)
        # Weighted score: positive=5, neutral=3, negative=1
        score = (positive * 5 + neutral * 3) / (total * 5) * 5 if total > 0 else 0
        await db.users.update_one({"_id": ObjectId(target_id)}, {"$set": {"seller_rating": round(score, 1)}})
    
    return {"message": "Feedback submitted"}

@router.get("/users/{user_id}/feedback")
async def get_user_feedback(user_id: str, page: int = 1, limit: int = 20):
    skip = (page - 1) * limit
    cursor = db.feedback.find({"to_user_id": user_id}).sort("created_at", -1).skip(skip).limit(limit)
    
    feedbacks = []
    async for f in cursor:
        f["_id"] = str(f["_id"])
        feedbacks.append(f)
    
    total = await db.feedback.count_documents({"to_user_id": user_id})
    
    return {"feedback": feedbacks, "total": total}

@router.get("/notifications")
async def get_notifications(user: dict = Depends(get_current_user), limit: int = 50):
    cursor = db.notifications.find({"user_id": user["_id"]}).sort("created_at", -1).limit(limit)
    notifications = []
    async for n in cursor:
        n["_id"] = str(n["_id"])
        notifications.append(n)
    
    unread_count = await db.notifications.count_documents({"user_id": user["_id"], "read": False})
    
    return {"notifications": notifications, "unread_count": unread_count}

@router.put("/notifications/{notification_id}/read")
async def mark_notification_read(notification_id: str, user: dict = Depends(get_current_user)):
    await db.notifications.update_one(
        {"_id": ObjectId(notification_id), "user_id": user["_id"]},
        {"$set": {"read": True}}
    )
    return {"message": "Marked as read"}

@router.put("/notifications/read-all")
async def mark_all_notifications_read(user: dict = Depends(get_current_user)):
    await db.notifications.update_many({"user_id": user["_id"]}, {"$set": {"read": True}})
    return {"message": "All marked as read"}
