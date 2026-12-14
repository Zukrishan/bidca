from fastapi import FastAPI
from starlette.middleware.cors import CORSMiddleware
import socketio

from app.config import logger, FRONTEND_URL, ADMIN_EMAIL, ADMIN_PASSWORD
from app.db import db, client
from app.pg import session_scope, engine
from app.seed import seed_admin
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
    
    # Seed admin (Postgres)
    async with session_scope() as s:
        await seed_admin(s)

    logger.info("BidCa.ca Full Auction Platform API started")

@fastapi_app.on_event("shutdown")
async def shutdown():
    client.close()
    await engine.dispose()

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
