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

# Proxy Bidding System
@router.post("/listings/{listing_id}/bid")
async def place_bid(listing_id: str, bid: BidCreate, user: dict = Depends(get_current_user), background_tasks: BackgroundTasks = None):
    try:
        listing = await db.listings.find_one({"_id": ObjectId(listing_id)})
    except:
        raise HTTPException(status_code=404, detail="Listing not found")
    
    if not listing:
        raise HTTPException(status_code=404, detail="Listing not found")
    
    if listing["status"] != "active":
        raise HTTPException(status_code=400, detail="This auction is not active")
    
    if listing["listing_type"] == "fixed_price":
        raise HTTPException(status_code=400, detail="This is a fixed-price listing")
    
    # Check if auction has ended
    end_time = datetime.fromisoformat(listing["end_time"])
    if datetime.now(timezone.utc) > end_time:
        raise HTTPException(status_code=400, detail="This auction has ended")
    
    # Check seller can't bid on own auction
    if str(listing["seller_id"]) == user["_id"]:
        raise HTTPException(status_code=400, detail="You cannot bid on your own auction")
    
    current_bid = listing["current_bid"]
    bid_increment = get_bid_increment(current_bid)
    min_bid = current_bid + bid_increment if listing["bid_count"] > 0 else current_bid
    
    if bid.max_bid < min_bid:
        raise HTTPException(status_code=400, detail=f"Minimum bid is ${min_bid:.2f}")
    
    # Proxy bidding logic
    current_max_bid = listing.get("highest_bidder_max_bid", 0) or 0
    current_highest_bidder = listing.get("highest_bidder_id")
    
    if current_highest_bidder and str(current_highest_bidder) == user["_id"]:
        # User is already highest bidder, just update their max
        if bid.max_bid <= current_max_bid:
            raise HTTPException(status_code=400, detail="Your new maximum must be higher than your current maximum bid")
        
        await db.listings.update_one(
            {"_id": ObjectId(listing_id)},
            {"$set": {"highest_bidder_max_bid": bid.max_bid}}
        )
        return {"message": "Maximum bid updated", "current_bid": current_bid, "your_max_bid": bid.max_bid}
    
    # Calculate new current bid
    if current_max_bid > 0:
        if bid.max_bid > current_max_bid:
            # New bidder wins, set price to previous max + increment
            new_current_bid = min(current_max_bid + bid_increment, bid.max_bid)
            new_highest_bidder = user["_id"]
            new_max_bid = bid.max_bid
            
            # Notify outbid user
            if current_highest_bidder:
                await create_notification(
                    str(current_highest_bidder),
                    "outbid",
                    f"You've been outbid on '{listing['title']}'! Current bid: ${new_current_bid:.2f}",
                    listing_id
                )
        else:
            # Current bidder stays, auto-bid up to new bid
            new_current_bid = min(bid.max_bid + bid_increment, current_max_bid)
            new_highest_bidder = current_highest_bidder
            new_max_bid = current_max_bid
            
            # Notify the new bidder they were outbid immediately
            await create_notification(
                user["_id"],
                "outbid",
                f"You were outbid on '{listing['title']}'. Current bid: ${new_current_bid:.2f}",
                listing_id
            )
    else:
        new_current_bid = listing["starting_bid"]
        new_highest_bidder = user["_id"]
        new_max_bid = bid.max_bid
    
    # Check reserve price
    reserve_met = True
    if listing.get("reserve_price"):
        reserve_met = new_current_bid >= listing["reserve_price"]
    
    # Create bid record
    bid_doc = {
        "listing_id": listing_id,
        "bidder_id": user["_id"],
        "bidder_name": user["full_name"],
        "amount": new_current_bid,
        "max_bid": bid.max_bid,
        "is_auto_bid": False,
        "created_at": datetime.now(timezone.utc).isoformat()
    }
    await db.bids.insert_one(bid_doc)
    
    # Update listing
    new_bid_increment = get_bid_increment(new_current_bid)
    await db.listings.update_one(
        {"_id": ObjectId(listing_id)},
        {
            "$set": {
                "current_bid": new_current_bid,
                "bid_increment": new_bid_increment,
                "highest_bidder_id": new_highest_bidder,
                "highest_bidder_name": user["full_name"] if str(new_highest_bidder) == user["_id"] else listing.get("highest_bidder_name"),
                "highest_bidder_max_bid": new_max_bid,
                "reserve_met": reserve_met
            },
            "$inc": {"bid_count": 1}
        }
    )
    
    # Update user stats
    await db.users.update_one({"_id": ObjectId(user["_id"])}, {"$inc": {"total_bids_placed": 1}})
    
    # Broadcast bid update
    await broadcast_bid_update(listing_id, {
        "listing_id": listing_id,
        "current_bid": new_current_bid,
        "bid_count": listing["bid_count"] + 1,
        "bid_increment": new_bid_increment,
        "reserve_met": reserve_met,
        "bidder_name": user["full_name"][:1] + "***"
    })
    
    return {
        "message": "Bid placed successfully",
        "current_bid": new_current_bid,
        "your_max_bid": bid.max_bid,
        "is_winning": str(new_highest_bidder) == user["_id"],
        "reserve_met": reserve_met
    }

# Sniper Bid
@router.post("/listings/{listing_id}/sniper-bid")
async def create_sniper_bid(listing_id: str, sniper: SniperBidCreate, user: dict = Depends(get_current_user)):
    try:
        listing = await db.listings.find_one({"_id": ObjectId(listing_id)})
    except:
        raise HTTPException(status_code=404, detail="Listing not found")
    
    if not listing or listing["status"] != "active":
        raise HTTPException(status_code=400, detail="Listing not available")
    
    if str(listing["seller_id"]) == user["_id"]:
        raise HTTPException(status_code=400, detail="You cannot bid on your own auction")
    
    end_time = datetime.fromisoformat(listing["end_time"])
    execute_time = end_time - timedelta(minutes=sniper.minutes_before_end)
    
    if execute_time <= datetime.now(timezone.utc):
        raise HTTPException(status_code=400, detail="Sniper bid time has already passed")
    
    sniper_doc = {
        "listing_id": listing_id,
        "user_id": user["_id"],
        "max_bid": sniper.max_bid,
        "minutes_before_end": sniper.minutes_before_end,
        "execute_at": execute_time.isoformat(),
        "status": "pending",
        "created_at": datetime.now(timezone.utc).isoformat()
    }
    
    await db.sniper_bids.insert_one(sniper_doc)
    
    return {"message": f"Sniper bid scheduled for {sniper.minutes_before_end} minutes before auction end"}

# Buy It Now
@router.post("/listings/{listing_id}/buy-now")
async def buy_it_now(listing_id: str, user: dict = Depends(get_current_user)):
    try:
        listing = await db.listings.find_one({"_id": ObjectId(listing_id)})
    except:
        raise HTTPException(status_code=404, detail="Listing not found")
    
    if not listing:
        raise HTTPException(status_code=404, detail="Listing not found")
    
    if listing["status"] != "active":
        raise HTTPException(status_code=400, detail="This listing is not active")
    
    if not listing.get("buy_it_now_price"):
        raise HTTPException(status_code=400, detail="This listing does not have a Buy It Now option")
    
    if str(listing["seller_id"]) == user["_id"]:
        raise HTTPException(status_code=400, detail="You cannot buy your own listing")
    
    bin_price = listing["buy_it_now_price"]
    
    # End auction immediately
    await db.listings.update_one(
        {"_id": ObjectId(listing_id)},
        {
            "$set": {
                "status": "sold",
                "winner_id": user["_id"],
                "sold_price": bin_price,
                "end_time": datetime.now(timezone.utc).isoformat(),
                "sold_via": "buy_it_now"
            }
        }
    )
    
    # Create transaction record
    transaction = {
        "listing_id": listing_id,
        "seller_id": str(listing["seller_id"]),
        "buyer_id": user["_id"],
        "amount": bin_price,
        "type": "buy_it_now",
        "status": "pending_payment",
        "created_at": datetime.now(timezone.utc).isoformat()
    }
    await db.transactions.insert_one(transaction)
    
    # Notify seller
    await create_notification(
        str(listing["seller_id"]),
        "item_sold",
        f"Your item '{listing['title']}' was sold via Buy It Now for ${bin_price:.2f}!",
        listing_id
    )
    
    # Update stats
    await db.users.update_one({"_id": ObjectId(user["_id"])}, {"$inc": {"total_purchases": 1, "auctions_won": 1}})
    await db.users.update_one(
        {"_id": listing["seller_id"]},
        {"$inc": {"total_sales": 1, "total_sales_amount": bin_price}}
    )
    
    # Broadcast auction end
    await broadcast_auction_end(listing_id, {"listing_id": listing_id, "sold_via": "buy_it_now", "price": bin_price})
    
    return {"message": "Purchase successful!", "price": bin_price}

# Best Offer
@router.post("/listings/{listing_id}/best-offer")
async def submit_best_offer(listing_id: str, offer: BestOfferCreate, user: dict = Depends(get_current_user)):
    try:
        listing = await db.listings.find_one({"_id": ObjectId(listing_id)})
    except:
        raise HTTPException(status_code=404, detail="Listing not found")
    
    if not listing or not listing.get("accepts_best_offer"):
        raise HTTPException(status_code=400, detail="This listing does not accept offers")
    
    if str(listing["seller_id"]) == user["_id"]:
        raise HTTPException(status_code=400, detail="You cannot make an offer on your own listing")
    
    offer_doc = {
        "listing_id": listing_id,
        "buyer_id": user["_id"],
        "buyer_name": user["full_name"],
        "amount": offer.offer_amount,
        "message": offer.message,
        "status": "pending",
        "created_at": datetime.now(timezone.utc).isoformat()
    }
    
    result = await db.offers.insert_one(offer_doc)
    
    # Notify seller
    await create_notification(
        str(listing["seller_id"]),
        "new_offer",
        f"New offer of ${offer.offer_amount:.2f} on '{listing['title']}'",
        listing_id
    )
    
    return {"message": "Offer submitted", "offer_id": str(result.inserted_id)}

@router.put("/offers/{offer_id}/respond")
async def respond_to_offer(
    offer_id: str,
    action: Literal["accept", "decline", "counter"],
    counter_amount: Optional[float] = None,
    user: dict = Depends(get_current_user)
):
    try:
        offer = await db.offers.find_one({"_id": ObjectId(offer_id)})
    except:
        raise HTTPException(status_code=404, detail="Offer not found")
    
    if not offer:
        raise HTTPException(status_code=404, detail="Offer not found")
    
    listing = await db.listings.find_one({"_id": ObjectId(offer["listing_id"])})
    if str(listing["seller_id"]) != user["_id"]:
        raise HTTPException(status_code=403, detail="Only the seller can respond to offers")
    
    if action == "accept":
        # Accept offer and end listing
        await db.offers.update_one({"_id": ObjectId(offer_id)}, {"$set": {"status": "accepted"}})
        await db.listings.update_one(
            {"_id": ObjectId(offer["listing_id"])},
            {
                "$set": {
                    "status": "sold",
                    "winner_id": offer["buyer_id"],
                    "sold_price": offer["amount"],
                    "sold_via": "best_offer"
                }
            }
        )
        
        await create_notification(
            offer["buyer_id"],
            "offer_accepted",
            f"Your offer of ${offer['amount']:.2f} was accepted!",
            offer["listing_id"]
        )
        
    elif action == "decline":
        await db.offers.update_one({"_id": ObjectId(offer_id)}, {"$set": {"status": "declined"}})
        await create_notification(
            offer["buyer_id"],
            "offer_declined",
            f"Your offer of ${offer['amount']:.2f} was declined",
            offer["listing_id"]
        )
        
    elif action == "counter":
        if not counter_amount:
            raise HTTPException(status_code=400, detail="Counter amount required")
        await db.offers.update_one(
            {"_id": ObjectId(offer_id)},
            {"$set": {"status": "countered", "counter_amount": counter_amount}}
        )
        await create_notification(
            offer["buyer_id"],
            "counter_offer",
            f"Seller countered with ${counter_amount:.2f}",
            offer["listing_id"]
        )
    
    return {"message": f"Offer {action}ed"}
