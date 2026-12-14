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

@router.get("/")
async def root():
    return {"message": "BidCa.ca API - Full Auction Platform", "status": "running"}

@router.get("/health")
async def health():
    return {"status": "healthy"}

@router.get("/categories")
async def get_categories():
    return {"categories": CATEGORIES}

@router.get("/cities")
async def get_cities():
    return {"cities": BC_CITIES}

@router.get("/provinces")
async def get_provinces():
    return {"provinces": PROVINCES}

# Popular search keywords
@router.get("/popular-keywords")
async def get_popular_keywords():
    # In production, this would be based on actual search analytics
    keywords = [
        "iPhone", "PS5", "MacBook", "Nintendo Switch", "AirPods",
        "Vintage Watch", "Hockey Cards", "Mountain Bike", "Camera",
        "Antique Furniture", "Gold Coins", "Electric Guitar"
    ]
    return {"keywords": keywords}
