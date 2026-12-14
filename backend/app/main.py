from fastapi import FastAPI
from starlette.middleware.cors import CORSMiddleware
import socketio

from app.config import logger, FRONTEND_URL, ADMIN_EMAIL, ADMIN_PASSWORD
from app.db import db, client
from app.security import hash_password, verify_password
from app.realtime import sio
from datetime import datetime, timezone
from app.routers import meta, auth, uploads, listings, bidding, engagement, dashboard, admin

fastapi_app = FastAPI(title="BidCa.ca API - Full Auction Platform")

# Startup event
@fastapi_app.on_event("startup")
async def startup():
    # Create indexes
    await db.users.create_index("email", unique=True)
    await db.listings.create_index([("status", 1), ("end_time", 1)])
    await db.listings.create_index([("category", 1), ("status", 1)])
    await db.listings.create_index([("seller_id", 1)])
    await db.listings.create_index([("title", "text"), ("description", "text")])
    await db.bids.create_index([("listing_id", 1), ("created_at", -1)])
    await db.bids.create_index([("bidder_id", 1)])
    await db.notifications.create_index([("user_id", 1), ("created_at", -1)])
    await db.watchlist.create_index([("user_id", 1), ("listing_id", 1)], unique=True)
    await db.feedback.create_index([("to_user_id", 1), ("created_at", -1)])
    await db.transactions.create_index([("buyer_id", 1)])
    await db.transactions.create_index([("seller_id", 1)])
    await db.login_attempts.create_index("identifier")
    
    # Seed admin
    admin_email = ADMIN_EMAIL
    admin_password = ADMIN_PASSWORD
    
    existing = await db.users.find_one({"email": admin_email})
    if existing is None:
        hashed = hash_password(admin_password)
        await db.users.insert_one({
            "email": admin_email,
            "password_hash": hashed,
            "full_name": "Admin",
            "city": "Vancouver",
            "postal_code": "V6B1A1",
            "province": "British Columbia",
            "role": "admin",
            "verification_status": "verified",
            "verification_badge": True,
            "is_suspended": False,
            "is_banned": False,
            "seller_rating": 5.0,
            "total_ratings": 0,
            "positive_ratings": 0,
            "neutral_ratings": 0,
            "negative_ratings": 0,
            "total_sales": 0,
            "total_sales_amount": 0,
            "total_purchases": 0,
            "total_bids_placed": 0,
            "auctions_won": 0,
            "created_at": datetime.now(timezone.utc).isoformat()
        })
        logger.info("Admin user seeded")
    elif not verify_password(admin_password, existing["password_hash"]):
        await db.users.update_one({"email": admin_email}, {"$set": {"password_hash": hash_password(admin_password)}})
        logger.info("Admin password updated")
    
    logger.info("BidCa.ca Full Auction Platform API started")

@fastapi_app.on_event("shutdown")
async def shutdown():
    client.close()

# Include routers (all under /api)
for _r in (meta, uploads, listings, bidding, engagement, dashboard, admin, auth):
    fastapi_app.include_router(_r.router, prefix="/api")

# CORS
fastapi_app.add_middleware(
    CORSMiddleware,
    allow_origins=[FRONTEND_URL],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Wrap with Socket.IO
socket_app = socketio.ASGIApp(sio, other_asgi_app=fastapi_app, socketio_path='/api/socket.io')
app = socket_app
