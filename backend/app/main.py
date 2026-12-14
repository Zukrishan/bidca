from fastapi import FastAPI
from starlette.middleware.cors import CORSMiddleware
import socketio

from app.config import logger, FRONTEND_URL, ADMIN_EMAIL, ADMIN_PASSWORD
from app.pg import session_scope, engine
from app.seed import seed_admin
from app.realtime import sio
from datetime import datetime, timezone
import asyncio
from app.jobs import run_scheduler
from app.routers import meta, auth, uploads, listings, bidding, engagement, dashboard, admin, account

fastapi_app = FastAPI(title="BidCa.ca API - Full Auction Platform")

# Startup event
@fastapi_app.on_event("startup")
async def startup():
    # Seed admin (Postgres)
    async with session_scope() as s:
        await seed_admin(s)

    fastapi_app.state.scheduler_task = asyncio.create_task(run_scheduler())

    logger.info("BidCa.ca Full Auction Platform API started")

@fastapi_app.on_event("shutdown")
async def shutdown():
    task = getattr(fastapi_app.state, "scheduler_task", None)
    if task:
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass
    await engine.dispose()

# Include routers (all under /api)
for _r in (meta, uploads, listings, bidding, engagement, dashboard, admin, auth, account):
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
