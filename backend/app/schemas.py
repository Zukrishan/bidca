from pydantic import BaseModel, Field, EmailStr
from typing import List, Optional, Literal

class UserRegister(BaseModel):
    email: EmailStr
    password: str
    full_name: str
    city: str
    postal_code: str
    province: str = "British Columbia"
    # Required to be true; defaults to false so the server can answer with a clear 400 instead of a 422
    age_confirmed: bool = False
    terms_accepted: bool = False

class VerifyEmailRequest(BaseModel):
    token: str = Field(min_length=1, max_length=200)

class UserLogin(BaseModel):
    email: EmailStr
    password: str

class AuctionCreate(BaseModel):
    title: str
    category: str
    subcategory: Optional[str] = None
    description: str
    city: str
    province: str = "British Columbia"
    starting_bid: float
    reserve_price: Optional[float] = None
    buy_it_now_price: Optional[float] = None
    duration_days: Literal[1, 3, 5, 7, 10] = 7
    images: List[str] = []
    condition: Literal["new", "like_new", "good", "fair", "poor"] = "good"
    accepts_best_offer: bool = False
    listing_type: Literal["auction", "fixed_price", "auction_bin"] = "auction"
    exchange_methods: List[str] = []
    attributes: dict = {}


class DraftCreate(BaseModel):
    """A draft only needs a title; everything else is optional until the seller submits."""
    title: str = Field(min_length=1, max_length=120)
    category: Optional[str] = None
    subcategory: Optional[str] = None
    description: Optional[str] = None
    city: Optional[str] = None
    condition: Optional[Literal["new", "like_new", "good", "fair", "poor"]] = None
    images: List[str] = []
    starting_bid: Optional[float] = None
    reserve_price: Optional[float] = None
    buy_it_now_price: Optional[float] = None
    duration_days: Optional[Literal[1, 3, 5, 7, 10]] = None
    accepts_best_offer: Optional[bool] = None
    listing_type: Optional[Literal["auction", "fixed_price", "auction_bin"]] = None
    exchange_methods: List[str] = []
    attributes: dict = {}


class DuplicateCheck(BaseModel):
    title: str = ""
    images: List[str] = []
    exclude_id: Optional[str] = None

class BidCreate(BaseModel):
    max_bid: float  # Proxy bidding - user's maximum bid

class SniperBidCreate(BaseModel):
    max_bid: float
    minutes_before_end: Literal[1, 2, 3, 5, 10] = 5

class BestOfferCreate(BaseModel):
    offer_amount: float
    message: Optional[str] = None

class FeedbackCreate(BaseModel):
    rating: Literal["positive", "neutral", "negative"]
    comment: str

class SavedSearchCreate(BaseModel):
    name: str
    query: str
    category: Optional[str] = None
    min_price: Optional[float] = None
    max_price: Optional[float] = None

class ListingUpdate(BaseModel):
    status: Optional[Literal["pending", "approved", "rejected", "active", "ended", "sold", "unsold"]] = None

class UserUpdate(BaseModel):
    verification_status: Optional[Literal["unverified", "pending", "verified"]] = None
    is_suspended: Optional[bool] = None
    is_banned: Optional[bool] = None

class VerificationSubmit(BaseModel):
    government_id_url: str
    selfie_url: str

class ReportCreate(BaseModel):
    reason: str
    description: str


class ListingEdit(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    category: Optional[str] = None
    subcategory: Optional[str] = None
    condition: Optional[Literal["new", "like_new", "good", "fair", "poor"]] = None
    images: Optional[List[str]] = None
    exchange_methods: Optional[List[str]] = None
    attributes: Optional[dict] = None
    city: Optional[str] = None
    accepts_best_offer: Optional[bool] = None
    starting_bid: Optional[float] = None
    reserve_price: Optional[float] = None
    buy_it_now_price: Optional[float] = None
    listing_type: Optional[Literal["auction", "fixed_price", "auction_bin"]] = None
    duration_days: Optional[Literal[1, 3, 5, 7, 10]] = None


class EmailPrefsUpdate(BaseModel):
    outbid: Optional[bool] = None
    ending_soon: Optional[bool] = None
    won: Optional[bool] = None
    offers: Optional[bool] = None
    newsletter: Optional[bool] = None

class ProfileUpdate(BaseModel):
    full_name: Optional[str] = None
    city: Optional[str] = None
    postal_code: Optional[str] = None
    email_prefs: Optional[EmailPrefsUpdate] = None
    # "" clears the value (display_name -> show full name, avatar_url -> default initials avatar)
    display_name: Optional[str] = None
    avatar_url: Optional[str] = None
    preferred_exchange: Optional[List[str]] = None

class DeleteAccount(BaseModel):
    password: str

class ContactMessage(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    email: EmailStr
    topic: Literal["account", "listing", "bidding", "safety", "other"]
    message: str = Field(min_length=10, max_length=5000)

class CounterResponse(BaseModel):
    action: Literal["accept", "decline"]

class DeliveryUpdate(BaseModel):
    # One of the listing's exchange methods; checked against the listing in the endpoint
    delivery_method: Literal["cash_pickup", "etransfer", "meet_public"]
    buyer_note: Optional[str] = Field(default=None, max_length=1000)
